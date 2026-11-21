"""Resume only unfinished stories; never rewrites shutdown or prior receipts."""
from pathlib import Path
import json,sys,hashlib,time
ROOT=Path(__file__).resolve().parents[2];BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE));sys.path.insert(0,str(ROOT/'english'))
from verify_full_native import ExpectedSink
from holiday_dialogue import HolidayDialogue
from engines import Engines
from speech_pipeline import SpeechPipeline
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    old=BASE/'full-native-check';out=BASE/'full-native-resume-001';out.mkdir(exist_ok=False);inputs=json.loads((old/'INPUTS.json').read_text());changed=[n for n,h in inputs.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h]
    if changed:raise RuntimeError('Candidate changed since shutdown: '+repr(changed))
    pause=json.loads((BASE/'SHUTDOWN_CHECKPOINT.json').read_text());d=HolidayDialogue(ROOT/'production_library/user-test-005');byid={x['story_id']:x for x in d.catalog};previous=[]
    for ident in pause['full_runtime_replay_completed_ids']:
        p=old/(ident+'.json');r=json.loads(p.read_text());segments=d._story(byid[ident],True)['segments'];expected=sum(x['samples']+int(x['pause_ms']*24) for x in segments)
        if not(r['id']==ident and r['segments']==len(segments) and r['samples']==expected and r['all_slots_returned'] and r['every_segment_PCM_identical_to_preflight']):raise RuntimeError('Prior receipt does not match immutable source: '+ident)
        previous.append({'id':ident,'path':str(p),'sha256':sha(p),'receipt':r})
    require_ids=pause['remaining_full_runtime_replay_ids'];(out/'RESUME_INPUTS.json').write_text(json.dumps({'previous_receipts':previous,'remaining_ids':require_ids,'old_input_file_sha256':sha(old/'INPUTS.json')},indent=2)+'\n');results=[];failure=None;start=time.perf_counter();engine=Engines(profile='compiled_e12_v1')
    try:
        for ident in require_ids:
            segments=d._story(byid[ident],True)['segments'];sink=ExpectedSink(segments);pipe=SpeechPipeline(engine,sink);pipe.record_limit=16;t=time.perf_counter()
            try:
                pipe.start(segments,2000+len(results));assert pipe.join(180);assert pipe.error is None,repr(pipe.error);assert sink.count==len(segments) and pipe.free.qsize()==3 and len(pipe.records)<=16
            finally:sink.close()
            r={'id':ident,'segments':sink.count,'samples':sink.samples,'nominal_s':sink.samples/24000,'PCM_stream_SHA256':sink.digest.hexdigest(),'wall_s':time.perf_counter()-t,'every_segment_PCM_identical_to_preflight':True,'streamed_source':True,'bounded_recent_record_count':len(pipe.records),'all_slots_returned':True};results.append(r);(out/(ident+'.json')).write_text(json.dumps(r,indent=2)+'\n');print(ident,'resumed PCM/order/pool passed',flush=True);(out/'CHECKPOINT.json').write_text(json.dumps({'prior_completed':len(previous),'new_completed':len(results),'total_completed':len(previous)+len(results)},indent=2)+'\n')
    except Exception as exc:failure=repr(exc)
    finally:engine.close()
    changed=[n for n,h in inputs.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h];allrows=[x['receipt'] for x in previous]+results;passed=not failure and not changed and len(allrows)==61;done={'task':'EN-LIBRARY-005-FULL-NATIVE-RESUME','passed':passed,'reused_valid_previous':len(previous),'newly_verified':len(results),'story_count':len(allrows),'segments':sum(x['segments'] for x in allrows),'nominal_hours':sum(x['nominal_s'] for x in allrows)/3600,'elapsed_s':time.perf_counter()-start,'first_failure':failure,'input_changes':changed,'old_receipts_modified':False,'actual_speaker_microphone_GUI_or_S3_tested':False};(out/'DONE.json').write_text(json.dumps(done,indent=2)+'\n');print(json.dumps(done,indent=2),flush=True);raise SystemExit(0 if passed else 1)
if __name__=='__main__':main()
