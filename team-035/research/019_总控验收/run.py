from pathlib import Path as P
import sys,csv,json,zipfile,io,tempfile,hashlib,wave,collections
q=P(__file__).resolve().parent
D=q.parent;A=D/'019/ZCode-A'
sys.path.insert(0,str(D/'zcode-analysis-011'))
from adapter11 import FrozenAdapter,torch,P7
torch.set_num_threads(2)
ad=FrozenAdapter()
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
L=D/'016/Harness-D/live-20261214/data'
s=P('<USER_HOME>/Documents/xwechat_files/[removed]/msg/file/2026-12/录音.zip')
with zipfile.ZipFile(s) as z:
 archive=zipfile.ZipFile(io.BytesIO(z.read(next(x for x in z.namelist() if x.endswith('S04.zip')))))
pc={r['id']:r['pcm_sha256'] for r in read(D/'018/ZCode-A/EVAL18_final2_p1401.csv') if r['set'] in ['dev200','user64_orig','user64_para']}
with tempfile.TemporaryDirectory(dir=q) as tmp,(q/'pred.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow('arm,item,top,match,decision,margin'.split(','))
 wav={r['item_id']:L/r['audio_path'] for r in map(json.loads,(L/'attempts.jsonl').open(encoding='utf8')) if r['take_kind']=='first'}
 for r in read(D/'018_录音预审/dev.csv'):
  assert r['speaker']=='S04'
  p=P(tmp)/r['id'];p.write_bytes(archive.read(r['file']));wav[r['id']]=p
 for m in ['p1401','p1402']:
  ad.model,_=P7.load_ctc(A/'runs'/('w19_'+m+'_s200.pt'),ad.device)
  rows=read(A/('EVAL19_w19_'+m+'.csv'))
  for r in rows:
   if r['set'] not in ['dev200','user64_orig','user64_para']:continue
   p=wav[r['id']]
   with wave.open(str(p)) as g:assert hashlib.sha256(g.readframes(g.getnframes())).hexdigest()==pc[r['id']]
   z=ad.transcribe(str(p),topk=3);top=z['ranked'][0]['tid']
   w.writerow([m,r['id'],top,int(top==r['top1_tid']),z['decision'],z['margin']]);f.flush()
  print(m,flush=True)


