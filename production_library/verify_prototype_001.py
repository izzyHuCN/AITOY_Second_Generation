"""Real native/sample file verification; output is checksums, never sound."""
from pathlib import Path
import argparse,contextlib,csv,hashlib,json,os,random,shutil,subprocess,sys,tempfile,time,wave
from unittest.mock import patch
ROOT=Path(__file__).resolve().parent.parent
sys.path[:0]=[str(ROOT/'english'),str(ROOT/'production_library')]
from engines import Engines
from bounded_tts import SLOT_BYTES,BoundedTTS
from holiday_cards import validate_card
from holiday_dialogue import HolidayDialogue
from speech_pipeline import SpeechPipeline
from import_prototype_audio import import_audio
import holiday_runtime as runtime
import numpy as np

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def require(value,message):
    if not value:raise AssertionError(message)
def rejected(fn):
    try:fn()
    except (ValueError,RuntimeError):return
    raise AssertionError('Expected rejection')
def wait(predicate):
    until=time.monotonic()+5
    while time.monotonic()<until:
        if predicate():return
        time.sleep(.002)
    raise AssertionError('Owner boundary timeout')

class ChecksumSink:
    def __init__(self,*a):self.hash=hashlib.sha256();self.samples=0;self.drains=0
    def play(self,slot,n,cancel):
        if not cancel.is_set():self.hash.update(memoryview(slot).cast('B')[:n*2]);self.samples+=n
    def flush(self):pass
    def drain_and_pause(self,*a):self.drains+=1
    def close(self):pass

def test_sample(card,out):
    for h in ['christmas','halloween']:validate_card(card,h)
    catalog=json.loads((card/'common/catalog.json').read_text())['stories']
    require(len(catalog)==4,'Expected four classics')
    d=HolidayDialogue(card,rng=random.Random(1));r=d.route('Tell me a story',now=0)
    require(r['action']=='story' and r['state']['holiday'] is None,'General story incorrectly blocked or labeled a holiday')
    r2=d.route('another story',now=1);require(r2['action']=='story' and r2['story_id']!=r['story_id'],'Another story repeated')
    r=d.route('When is it?',now=2);require(r.get('decision') not in ('halloween.date','christmas.date'),'General story invented holiday date')
    for query,sid in [('Read the tortoise and the hare','S022'),('Tell me the lion and the mouse','S023'),('Read the fox and the tiger','S054'),('Read the proud fox and the crab','S060')]:
        require(HolidayDialogue(card).route(query)['story_id']==sid,'Exact classic title failed')
    for h,month in [('christmas','December 25'),('halloween','October 31')]:
        d=HolidayDialogue(card);d.route('What is '+h+'?',now=0);require(month in d.route('When is it?',now=1)['text'],'Holiday context regressed')
    # Corrupt/missing file tests use a separate temporary card; real sample untouched.
    with tempfile.TemporaryDirectory(dir=out) as temp:
        copy=Path(temp)/'card';shutil.copytree(card,copy);story=copy/catalog[0]['text'];original=story.read_bytes();story.write_bytes(original+b'changed')
        rejected(lambda:validate_card(copy,'christmas'));story.write_bytes(original);story.unlink();rejected(lambda:validate_card(copy,'christmas'))
    engine=Engines();results=[]
    try:
        for row in catalog:
            doc=json.loads((card/row['segments']).read_text());sink=ChecksumSink();pipe=SpeechPipeline(engine,sink);pipe.start(doc['segments'],10)
            require(pipe.join(30) and pipe.error is None,'Real classic pipeline failed')
            expected=sum(s['samples']+int(s['pause_ms']*24) for s in doc['segments'])
            require(sink.samples==expected and len(pipe.records)==len(doc['segments']) and pipe.free.qsize()==3,'Story sample/order/slot loss')
            require([x['number'] for x in pipe.records]==list(range(len(doc['segments']))),'Story reordered')
            require(sum(s.nbytes for s in pipe.slots)==3*SLOT_BYTES,'PCM budget changed')
            results.append({'id':row['story_id'],'segments':len(doc['segments']),'samples':sink.samples,'sha256_PCM_including_pauses':sink.hash.hexdigest(),'real_native_pipeline':True})
        tracks=json.loads((card/'common/music/SCORES_AND_SOURCES.json').read_text())
        for row in tracks:
            source=card/row['file'];require(sha(source)==row['sha256'],'Music changed')
            sink=ChecksumSink();pipe=SpeechPipeline(engine,sink);pipe.start([],11,music=source)
            require(pipe.join(30) and pipe.error is None and pipe.free.qsize()==3,'Complete music pipeline failed')
            require(abs(sink.samples/24000-row['duration_seconds'])<.01,'Music truncated')
            # Independent decoder stream checks every byte, without keeping full PCM.
            cmd=[str(ROOT/'english/tools/audio/ffmpeg.exe'),'-nostdin','-v','error','-i',str(source),'-f','s16le','-ac','1','-ar','24000','pipe:1']
            proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));digest=hashlib.sha256();count=0
            while block:=proc.stdout.read(65536):digest.update(block);count+=len(block)
            require(proc.wait()==0,'Reference decoder failed');proc.stdout.close()
            require(count==sink.samples*2 and digest.hexdigest()==sink.hash.hexdigest(),'Music three-slot pipeline bytes differ from decoder')
            results.append({'id':row['music_id'],'samples':sink.samples,'duration_s':sink.samples/24000,'sha256_PCM':sink.hash.hexdigest(),'independent_full_decode_identical':True})
    finally:engine.close()
    (out/'NATIVE_SAMPLE.json').write_text(json.dumps(results,indent=2)+'\n')
    # Actual owner loop, native prompts, checksum output and blocking fake input.
    objects={};events=[]
    class Sink(ChecksumSink):
        def __init__(self,*a):super().__init__();objects['sink']=self
    class Mic:
        def __init__(self,*a):self.calls=0;objects['mic']=self
        def capture(self,cancel,*a):
            require(objects['sink'].drains>0,'Microphone capture before prompt drained')
            self.calls+=1;cancel.wait(5);return 'cancelled',None
    with patch.multiple(runtime,DeviceSink=Sink,Microphone=Mic):
        app=runtime.HolidayRuntime(lambda e,**f:events.append({'event':e,**f}),card_root=card)
        try:
            require(app.card_root==card.resolve() and len(app.music)==2,'Card root not used by owner')
            app.handle('MusicShort');wait(lambda:any(e['event']=='segment_played' for e in events));app.handle('MusicLong');wait(lambda:app.controller.mode=='idle')
            app.handle('TalkLong');wait(lambda:objects['mic'].calls==1);app.handle('TalkLong');wait(lambda:app.controller.mode=='idle')
            require([e['role'] for e in events if e['event']=='talk_notice_finished']==['open','close'],'Prompt sequence regressed')
            require(not [e for e in events if e['event'] in ('error','pipeline_failure')],'Owner failed')
        finally:app.close()
        require(not app.worker.is_alive(),'Owner resource leak')
    (out/'OWNER_SAMPLE.json').write_text(json.dumps({'events':events,'devices':'checksum sink + fake blocking microphone','real_native_used':True,'released':True},indent=2)+'\n')

def test_import(out):
    with tempfile.TemporaryDirectory(dir=out) as temp:
        p=Path(temp);catalog=p/'catalog.csv';catalog.write_text('id,artist,requested_title\nMTEST,synthetic test fixture,one second tone\n');source=p/'fixture.wav'
        pcm=(np.sin(np.arange(24000)*2*np.pi*440/24000)*1000).astype(np.int16)
        with wave.open(str(source),'wb') as f:f.setnchannels(1);f.setsampwidth(2);f.setframerate(24000);f.writeframes(pcm.tobytes())
        before=sha(source);assets=p/'assets'
        def call(ident='MTEST',file=source,expected=1):return import_audio(ident,file,'user_provided','Synthetic fixture only;not an artist recording',assets,catalog,expected)
        rejected(lambda:call('MISSING'));rejected(lambda:call(expected=20));require(not assets.exists(),'Rejected import wrote assets')
        bad=p/'bad.mp3';bad.write_bytes(b'not audio');rejected(lambda:call(file=bad));require(not assets.exists(),'Corrupt input wrote assets')
        record=call();require(record['commercial_distribution_rights']=='pending' and record['private_sample_technical_ready'],'Commercial pending incorrectly blocks private intake')
        require(record['file_probe']['decoded_pcm_samples']==24000 and sha(source)==before,'Import corrupted or changed source')
        require(sha(Path(record['asset_path']))==before,'Imported source bytes differ')
        (out/'IMPORT_CHECKS.json').write_text(json.dumps({'unknown_id_rejected':True,'wrong_duration_rejected':True,'corrupt_file_rejected':True,'negative_checks_wrote_no_assets':True,'commercial_pending_did_not_block':True,'input_and_copied_SHA_identical':True,'fixture':'synthetic tone, never an artist recording'},indent=2)+'\n')

def main():
    p=argparse.ArgumentParser();p.add_argument('--output-dir',type=Path,required=True);a=p.parse_args();out=a.output_dir.resolve();out.mkdir(parents=True,exist_ok=False)
    frozen=ROOT/'transition-20261116/en-prototype-001/FROZEN.json';original=frozen.read_bytes();manifest=json.loads(original)
    def differences():return [name for name,want in manifest['files'].items() if not (ROOT/name).is_file() or sha(ROOT/name)!=want['sha256'] or (ROOT/name).stat().st_size!=want['bytes']]
    before=differences();runs=[];failure=None;start=time.perf_counter()
    try:
        require(not before,'Frozen candidate mismatch: '+str(before))
        test_import(out);test_sample(ROOT/manifest['card_root'],out)
        env=dict(os.environ,AITOY_VERIFY_OUTPUT=str(out),PYTHONDONTWRITEBYTECODE='1')
        commands=[[sys.executable,'-B','-X','utf8',str(ROOT/'english'/n)] for n in ['check_ui_hold_004.py','check_talk_notices_002.py','holiday_checks_004.py']]
        commands.append([sys.executable,'-B','-X','utf8',str(ROOT/'english/verify_ui_runtime_004.py'),'--output-dir',str(out/'isolated-004-regression')])
        for number,command in enumerate(commands,1):
            r=subprocess.run(command,cwd=ROOT/'english',env=env,capture_output=True,text=True,encoding='utf8');(out/f'regression-{number}.log').write_text(r.stdout+r.stderr,encoding='utf8');runs.append({'command':command,'exit_code':r.returncode});require(r.returncode==0,'Regression failed '+str(number))
    except Exception as exc:failure=repr(exc)
    after=differences();passed=not failure and not after and frozen.read_bytes()==original
    done={'task':'EN-PROTOTYPE-001','status':'mechanical_complete_pending_codex_and_adult_listening_review' if passed else 'failed','passed':passed,'before_mismatches':before,'after_mismatches':after,'frozen_SHA256':hashlib.sha256(original).hexdigest(),'frozen_files':len(manifest['files']),'failure':failure,'runs':runs,'elapsed_s':time.perf_counter()-start,'real_native_nano':True,'speaker_microphone_GUI_flash_used':False,'ASR_quality_tested':False,'child_or_commercial_accepted':False,'15min_playback_1hr_stress_S3_accepted':False}
    (out/'DONE.json').write_text(json.dumps(done,indent=2)+'\n');print(json.dumps(done,indent=2));raise SystemExit(0 if passed else 1)
if __name__=='__main__':main()
