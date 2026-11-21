"""Full61 playback-path checksum verification, not audible/real-time playback."""
from pathlib import Path
import sys,json,hashlib,time
import numpy as np
ROOT=Path(__file__).resolve().parents[2];BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'english'))
from engines import Engines
from holiday_dialogue import HolidayDialogue
from speech_pipeline import SpeechPipeline
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class ExpectedSink:
    def __init__(self,segments):self.expected=iter(segments);self.count=0;self.samples=0;self.digest=hashlib.sha256()
    def play(self,slot,n,cancel):
        if cancel.is_set():return
        row=next(self.expected);raw=row['samples'];pause=int(row['pause_ms']*24)
        if row['number']!=self.count or n!=raw+pause:raise AssertionError('Playback count/order/samples mismatch')
        data=memoryview(slot).cast('B')[:raw*2]
        if hashlib.sha256(data).hexdigest()!=row['PCM_sha256']:raise AssertionError('Native playback PCM differs from real preflight')
        if np.any(slot[raw:n]):raise AssertionError('Pause tail not silent')
        self.digest.update(memoryview(slot).cast('B')[:n*2]);self.samples+=n;self.count+=1
    def flush(self):pass
    def close(self):
        if hasattr(self.expected,'close'):self.expected.close()
def main():
    out=BASE/'full-native-check';out.mkdir(exist_ok=False);card=ROOT/'production_library/user-test-005';assets=[p for p in card.rglob('*') if p.is_file()]
    critical=[ROOT/'english'/n for n in ['engines.py','bounded_tts.py','speech_pipeline.py','holiday_cards.py','holiday_dialogue.py','build/babytalk_host_compiled.dll','models/citrinet256_int4.mmrt']];before={p.relative_to(ROOT).as_posix():sha(p) for p in assets+critical};(out/'INPUTS.json').write_text(json.dumps(before,indent=2)+'\n')
    d=HolidayDialogue(card);engine=Engines(profile='compiled_e12_v1');results=[];start=time.perf_counter();failure=None
    try:
        for item in d.catalog:
            selected=d._story(item,True);segments=selected['segments'];sink=ExpectedSink(segments);pipe=SpeechPipeline(engine,sink);pipe.record_limit=16;generation=1000+len(results);t=time.perf_counter()
            try:
                pipe.start(segments,generation);assert pipe.join(180),'Native stream worker timeout';assert pipe.error is None,repr(pipe.error);assert sink.count==len(segments);assert pipe.free.qsize()==3 and len(pipe.records)<=16
            finally:sink.close()
            row={'id':item['story_id'],'segments':sink.count,'samples':sink.samples,'nominal_s':sink.samples/24000,'PCM_stream_SHA256':sink.digest.hexdigest(),'wall_s':time.perf_counter()-t,'every_segment_PCM_identical_to_preflight':True,'streamed_source':True,'bounded_recent_record_count':len(pipe.records),'all_slots_returned':True};results.append(row);(out/(item['story_id']+'.json')).write_text(json.dumps(row,indent=2)+'\n');print(item['story_id'],sink.count,'PCM/order/pool passed',flush=True);(out/'CHECKPOINT.json').write_text(json.dumps({'completed':len(results),'requested':61,'elapsed_s':time.perf_counter()-start},indent=2)+'\n')
        assert 'sanotts.nano_g2p' not in sys.modules and 'spacy' not in sys.modules,'Build frontend unexpectedly imported during playback'
    except Exception as exc:failure=repr(exc)
    finally:engine.close()
    changed=[name for name,digest in before.items() if not (ROOT/name).is_file() or sha(ROOT/name)!=digest];passed=len(results)==61 and not failure and not changed;done={'task':'EN-LIBRARY-005-FULL-NATIVE','passed':passed,'story_count':len(results),'segments':sum(x['segments'] for x in results),'nominal_native_hours':sum(x['nominal_s'] for x in results)/3600,'elapsed_s':time.perf_counter()-start,'first_failure':failure,'input_changes':changed,'runtime_G2P_neural_model_or_spacy_used':False,'actual_nano_used':True,'whole_story_PCM_saved':False,'actual_speaker_or_microphone_used':False,'real_time_19hr_playback_or_listening_accepted':False,'S3_accepted':False};(out/'DONE.json').write_text(json.dumps(done,indent=2)+'\n');print(json.dumps(done,indent=2),flush=True);raise SystemExit(0 if passed else 1)
if __name__=='__main__':main()
