"""Independent new-runtime copy: real ASR/TTs/cards with network/audio denied."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EN = ROOT/'english'
COPY = HERE/('isolated-holiday-runtime-'+uuid.uuid4().hex[:8])

CHILD = r'''
import hashlib,json,pathlib,socket,sys
root=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(root))
def blocked(*args,**kwargs):raise RuntimeError('Network/audio forbidden in this independent check')
socket.socket.connect=blocked
import sounddevice as sd
sd.RawInputStream=sd.RawOutputStream=sd.InputStream=sd.OutputStream=blocked
import holiday_runtime
from engines import read_wav
from bounded_tts import BoundedTTS,SLOT_BYTES
import numpy as np
events=[]
app=holiday_runtime.HolidayRuntime(lambda event,**kw:events.append({'event':event,**kw}),holiday='halloween')
try:
 actual,timing=app.engine.asr(read_wav(root/'samples/goforward.wav'))
 assert actual=='go forward ten meters'
 d=app.dialogue
 answers=[d.route(q,now=i+1) for i,q in enumerate(['What is Halloween?','When is it?','What about Christmas?','When is it?'])]
 assert 'October 31' in answers[1]['text'] and 'December 25' in answers[3]['text']
 named=d.route('Can I hear The Blue Scarf?',now=6)
 assert named['action']=='story' and named['story_id']=='blue_scarf'
 tts=BoundedTTS(app.engine);slot=np.empty(SLOT_BYTES//2,np.int16)
 n,stats=tts.synthesize_into('The moon is bright.',slot,tts.token())
 assert n>0 and np.any(slot[:n])
 imports=[]
 forbidden=[]
 markers=('\\harness\\sg-','\\previews\\','\\software_next\\','\\work\\codex-','aitoy-next-lab')
 for module in tuple(sys.modules.values()):
  file=getattr(module,'__file__',None)
  if file:
   path=str(pathlib.Path(file).resolve());imports.append(path)
   if any(marker in path.lower() for marker in markers):forbidden.append(path)
 assert not forbidden
 report={'passed':True,'actual_wav_asr':actual,'actual_nano_samples':n,'nano_stats':stats,
         'holiday_contexts_correct':True,'story_loaded_from_isolated_card':True,
         'network_and_device_constructors_denied':True,'forbidden_imports':forbidden,
         'loaded_module_paths':sorted(set(imports)),'microphone_opened':False,
         'actual_audio_played':False,'S3_accepted':False}
finally:
 app.close()
assert not app.worker.is_alive()
report['worker_released']=True
(root/'RESULT.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k not in ('loaded_module_paths','nano_stats')}))
'''


def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):
            h.update(b)
    return h.hexdigest()


def main():
    COPY.mkdir(exist_ok=False)
    selected=list(EN.glob('*.py'))
    for tree in ('tf-card','models'):
        selected.extend(p for p in (EN/tree).rglob('*') if p.is_file())
    selected.extend(EN/p for p in ('build/babytalk_host.dll','samples/goforward.wav','tools/audio/ffmpeg.exe'))
    rows=[]
    for source in selected:
        rel=source.relative_to(EN)
        before=digest(source)
        target=COPY/rel;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,target)
        if not before==digest(source)==digest(target):
            raise RuntimeError('Runtime source changed during isolated copy: '+str(rel))
        rows.append({'path':rel.as_posix(),'sha256':before,'bytes':source.stat().st_size})
    (COPY/'probe_isolated.py').write_text(CHILD,encoding='utf-8')
    command=[str(EN/'.venv/Scripts/python.exe'),'-I','-B','-X','utf8',str(COPY/'probe_isolated.py')]
    result=subprocess.run(command,cwd=COPY,capture_output=True,text=True,encoding='utf-8',timeout=60)
    (HERE/'runtime-independent-review.log').write_text(result.stdout+result.stderr,encoding='utf-8')
    report={'kind':'independent_isolated_holiday_runtime','passed':result.returncode==0,
            'legacy_dependency_free':result.returncode==0,'source_files':rows,
            'source_count':len(rows),'exit_code':result.returncode,
            'command':command,'result':(COPY/'RESULT.json').relative_to(HERE).as_posix(),
            'actual_audio_played':False,'S3_accepted':False}
    (HERE/'runtime-independent-review.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(result.stdout+result.stderr)
    print(json.dumps({k:v for k,v in report.items() if k not in ('source_files','command')}))
    return 0 if result.returncode==0 else 1


if __name__=='__main__':
    raise SystemExit(main())
