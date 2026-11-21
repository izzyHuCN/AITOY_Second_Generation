"""Apply only after the previous demo has stopped; preserve the frozen candidate."""
from pathlib import Path
import hashlib,json,shutil,sys
P=Path(__file__).resolve().parent;ROOT=P.parent
sys.path.insert(0,str(ROOT))
def main():
    if sys.argv[1:]!=['--apply']:raise SystemExit('Explicit --apply required after trial-stop authorization')
    from runtime_lock import DemoLock
    lock=DemoLock()
    try:
        baseline=json.loads((P/'BASELINE.json').read_text())
        for name,want in baseline['base_sha256'].items():
            if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=want:raise RuntimeError('Live baseline changed; refusing apply: '+name)
        assert (ROOT/'history/first-live-trial-20261115/PRESERVATION.json').is_file()
        for name in ['router.py','demo.py','audio_loop.py','event_log.py']:shutil.copyfile(P/name,ROOT/name)
        (P/'APPLIED.json').write_text(json.dumps({'applied':True,'previous_trial_preserved':'history/first-live-trial-20261115','raw_user_logs_modified':False,'native_DLL_modified':False,'files':{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in ['router.py','demo.py','audio_loop.py','event_log.py']}},indent=2)+'\n')
    finally:lock.close()
    print('Prepared patch applied after baseline and single-instance checks')
if __name__=='__main__':main()
