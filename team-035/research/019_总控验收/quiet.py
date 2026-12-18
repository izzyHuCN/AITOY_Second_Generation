from pathlib import Path as P
import json,csv,sys,zipfile,hashlib,wave,io,numpy as np,collections
q=P(__file__).resolve().parent;d=q.parent
sys.path[:0]=[str(d/'zcode-analysis-011'),str(d/'019/ZCode-A')]
from adapter11 import FrozenAdapter,torch,P7
import eval19 as e
torch.set_num_threads(2)
ad=FrozenAdapter()
src=P('<USER_HOME>/Documents/xwechat_files/[removed]/msg/file/2026-12')
outer=zipfile.ZipFile(src/'录音.zip')
archives={'S01':zipfile.ZipFile(src/'33f6e39befa9-5-S01.zip')}
for s in ['S02','S03']:archives[s]=zipfile.ZipFile(io.BytesIO(outer.read(next(x for x in outer.namelist() if x.endswith(s+'.zip')))))
read=e.csvrows
v={x['编号']:x['意图'] for x in read(d.parent/'新版1000句审阅稿.csv')}
weak={x['id'] for x in read(d/'018/ZCode-B/weak/results/WEAK_SET_PER_ROW.csv')}
paired={y['id'] for x in e.jsonl(d/'018/ZCode-A/logs/final2_p1401.jsonl') for y in x.get('ordered_samples',[]) if y['kind']=='pair'}
data=[]
for x in read(d/'018_录音预审/train_candidate.csv'):
 if x['id'] not in weak:continue
 raw=archives[x['speaker']].read(x['file']);assert hashlib.sha256(raw).hexdigest()==x['sha256']
 data.append(('weak115',x['id'],e.E18.read_wav_bytes(raw),v[x['id']]))
for x in e.E18.dev200():data.append(('S04',x['id'],x['pcm'],v[x['id']]))
for g,l in e.user_sets().items():
 if g in ['user_orig','user_para']:
  for x in l:data.append(('user',x['id'],x['pcm'],x['intent']))
for g,l in e.eval5.load_sets().items():
 if g in ['hist98','diag40','f011','oos50']:
  for x in l:data.append((g,x['id'],P7.read_wav(x['wav']),v.get(x['id'],'-')))
with (q/'quiet.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow('set,id,in_pair,peak,p20,trigger,model,floor,frames,top,ok,decision,gate'.split(','))
 for arm in ['p1401','p1402']:
  ad.model,_=P7.load_ctc(d/f'019/ZCode-A/runs/w19_{arm}_s200.pt',ad.device)
  for g,k,pcm,intent in data:
   rms=P7._rms_frames(pcm,320)
   peak=max(rms);noise=np.percentile(rms,20)
   use=peak<.06 and noise<.005
   for floor in ([.02,.005] if use else [.02]):
    if not use and g!='weak115':
     w.writerow([g,k,int(k in paired),peak,noise,0,arm,floor]+['']*5);continue
    ad.pipe['trim']['abs_floor_rms']=floor
    P7.read_wav=lambda x:pcm
    z=ad.transcribe('local',topk=3);t=z['ranked'][0]['tid']
    w.writerow([g,k,int(k in paired),peak,noise,int(use),arm,floor,z['frames'],t,int(v[t]==intent),z['decision'],int(z['decision']=='accept' and z['margin']>=.5)]);f.flush()
  print(arm,flush=True)
