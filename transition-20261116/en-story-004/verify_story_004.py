"""Frozen regression + actual native story path; no window/audio device opened."""
from pathlib import Path
import sys,json,hashlib,os,subprocess,argparse,time
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];BASE=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT/'english'),str(ROOT/'production_library')]
from holiday_dialogue import HolidayDialogue
from bounded_tts import BoundedTTS,SLOT_BYTES
from engines import Engines
from speech_pipeline import SpeechPipeline
from verify_prototype_001 import test_sample,ChecksumSink
import holiday_runtime as runtime
import numpy as np
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def require(v,msg):
    if not v:raise AssertionError(msg)
def wait(predicate,seconds=60):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        if predicate():return
        time.sleep(.005)
    raise AssertionError('Owner boundary timeout')
def new_checks(out):
    card=ROOT/'production_library/user-test-004';observed=[]
    for raw in ['hello tell me gristmas storiog','tam me a stary','tell me a stori','could you tell me a stary']:
        d=HolidayDialogue(card);a=d.route(raw,now=0,input_mode='asr_final');require(a.get('decision')=='stories.asr_confirmation' and a['original_transcript']==raw and a['action']=='speak','ASR repair bypassed confirmation or rewrote transcript');b=d.route('yes please',now=1,input_mode='asr_final');require(b['action']=='story','Confirmed ASR hint did not start a story');observed.append({'raw':raw,'offer':a,'confirmed_story':b['story_id']})
    for raw in ['Can you tell me a story?','Hello tell me a story','Can you tell me stories?']:
        require(HolidayDialogue(card).route(raw)['action']=='story','Natural generic request failed')
    d=HolidayDialogue(card);a=d.route('Tell me a Christmas story',now=0);require(a.get('decision')=='stories.holiday_missing_offer_common','Missing holiday mislabeled exhausted');b=d.route('Yes please',now=1);require(b['action']=='story' and b['state']['holiday'] is None,'Common story mislabeled holiday')
    d=HolidayDialogue(card);d.route('tam me a stary',now=0,input_mode='asr_final');require(d.route('no thanks',now=1)['decision']=='stories.confirm_declined','Decline ignored');require(d.route('yes please',now=2)['action']!='story','Declined hint resurrected')
    negative=['Do not tell me a stary','I wish you would tell me a stary','My mother said tell me a stary','Pretend to tell me a stary','Tell my mom a stary','Can you tell me about a star?','I will tell you a story','Read "tam me a stary"']
    for raw in negative:
        a=HolidayDialogue(card).route(raw,input_mode='asr_final');require(a.get('decision')!='stories.asr_confirmation' and a['action']!='story','Unexpected story action/confirmation for '+raw)
    require(HolidayDialogue(card).route('tam me a stary')['action']!='story','Typed damaged words auto-executed')
    d=HolidayDialogue(card);d.route('tam me a stary',now=0,input_mode='asr_final');require(d.route('stop',now=1)['action']=='stop','Stop lost priority');require(d.route('yes',now=2)['action']!='story','Stopped hint resurrected')
    # Every new spoken clarification uses the actual fixed native sink.
    engine=Engines()
    try:
        tts=BoundedTTS(engine);slot=np.empty(SLOT_BYTES//2,np.int16);phrases=['Would you like a story?','Please say yes or no.','I have no Christmas story on this card.','Would you like another story?','All right.','You can ask for a story later.','There are no stories in this group on this card.']
        for s in phrases:
            n,stats=tts.synthesize_into(s,slot,tts.token());require(n+2400<=120000 and not stats['clipped_samples'],'Clarification capacity or clipping')
        row=next(x for x in HolidayDialogue(card).catalog if x['story_id']=='S007');doc=json.loads((card/row['segments']).read_text());text=(card/row['text']).read_text().strip();require(''.join(s['text'] for s in doc['segments']).replace(' ','')==text.replace(' ',''),'Long story lost/repeated text')
        sink=ChecksumSink();pipe=SpeechPipeline(engine,sink);pipe.start(doc['segments'],444);require(pipe.join(60) and pipe.error is None,'Full native long-story pipeline failed');want=sum(s['samples']+int(s['pause_ms']*24) for s in doc['segments']);require(sink.samples==want and len(pipe.records)==554 and pipe.free.qsize()==3,'Long story sample loss/slot leak');require([x['number'] for x in pipe.records]==list(range(554)),'Long story order changed')
        (out/'LONG_STORY.json').write_text(json.dumps({'real_native_nano':True,'segments':554,'samples':sink.samples,'audio_nominal_s':sink.samples/24000,'PCM_checksum':sink.hash.hexdigest(),'source_full_coverage_verified':True,'pool_bytes':sum(s.nbytes for s in pipe.slots),'all_slots_returned':True,'audible_playback_tested':False,'child_or_S3_accepted':False},indent=2)+'\n')
    finally:engine.close()
    # Real owner loop + native prompts/story; only I/O devices replaced.
    events=[];instances={}
    class Sink(ChecksumSink):
        def __init__(self,*a):super().__init__();instances['sink']=self
    class Mic:
        def __init__(self,*a):self.calls=0;instances['mic']=self
        def capture(self,cancel,*a):self.calls+=1;cancel.wait(60);return 'cancelled',None
    with patch.multiple(runtime,DeviceSink=Sink,Microphone=Mic):
        app=runtime.HolidayRuntime(lambda e,**f:events.append({'event':e,**f}),card_root=card)
        try:
            app.handle('CatalogStory:S023');wait(lambda:any(e['event']=='catalog_story_finished' for e in events));wait(lambda:instances['mic'].calls==1)
            require([e['role'] for e in events if e['event']=='talk_notice_finished']==['open'],'Catalog open did not greet')
            require(any(e['event']=='catalog_story_started' and e['ASR_tested'] is False for e in events),'Catalog falsely claimed ASR success')
            app.handle('TalkLong');wait(lambda:app.controller.mode=='idle');require([e['role'] for e in events if e['event']=='talk_notice_finished']==['open','close'],'Catalog close did not say goodbye')
            require(not [e for e in events if e['event'] in ('error','pipeline_failure')],'Catalog owner failure')
            before=app.controller.generation
            try:app.handle('CatalogStory:NOT_A_STORY')
            except ValueError:pass
            else:raise AssertionError('Unknown catalog ID accepted')
            require(app.controller.generation==before,'Rejected ID mutated generation')
        finally:app.close()
        require(not app.worker.is_alive(),'Catalog owner leaked')
    (out/'STORY_INPUT_CHECKS.json').write_text(json.dumps({'raw_ASR_examples':observed,'negative_cases':negative,'clarifications_native_preflight':True,'catalog_owner_used_real_native':True,'catalog_events':events,'user_original_microphone_error_rate_improvement_proven':False,'speakers_microphone_GUI_opened':False},ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def main():
    p=argparse.ArgumentParser();p.add_argument('--output-dir',type=Path,required=True);a=p.parse_args();out=a.output_dir.resolve();out.mkdir(parents=True,exist_ok=False);f=BASE/'FROZEN.json';raw=f.read_bytes();frozen=json.loads(raw)
    def changes():return [n for n,v in frozen['files'].items() if not (ROOT/n).is_file() or sha(ROOT/n)!=v['sha256']]
    before=changes();runs=[];failure=None;start=time.perf_counter()
    try:
        require(not before,'Input freeze mismatch '+str(before));new_checks(out);test_sample(ROOT/'production_library/prototype-card-002',out)
        env=dict(os.environ,AITOY_VERIFY_OUTPUT=str(out),PYTHONDONTWRITEBYTECODE='1')
        commands=[[sys.executable,'-B','-X','utf8',str(ROOT/'english'/n)] for n in ['check_ui_hold_004.py','check_talk_notices_002.py','holiday_checks_004.py']]+[[sys.executable,'-B','-X','utf8',str(ROOT/'english/verify_ui_runtime_004.py'),'--output-dir',str(out/'isolated-004')]]
        for i,command in enumerate(commands,1):
            r=subprocess.run(command,cwd=ROOT/'english',env=env,capture_output=True,text=True,encoding='utf8');(out/f'regression-{i}.log').write_text(r.stdout+r.stderr,encoding='utf8');runs.append({'command':command,'exit_code':r.returncode});require(r.returncode==0,'Regression failed '+str(i))
    except Exception as exc:failure=repr(exc)
    after=changes();passed=not failure and not after and f.read_bytes()==raw;done={'task':'EN-STORY-004','passed':passed,'status':'mechanical_complete_pending_user_audible_review' if passed else 'failed','first_failure':failure,'inputs':len(frozen['files']),'before_mismatches':before,'after_mismatches':after,'frozen_sha256':hashlib.sha256(raw).hexdigest(),'runs':runs,'elapsed_s':time.perf_counter()-start,'actual_microphone_ASR_quality_retested':False,'GUI_audio_devices_serial_flash_used':False,'actual_23min_audible_playback_accepted':False,'S3_child_or_commercial_accepted':False};(out/'DONE.json').write_text(json.dumps(done,indent=2)+'\n');print(json.dumps(done,indent=2));raise SystemExit(0 if passed else 1)
if __name__=='__main__':main()
