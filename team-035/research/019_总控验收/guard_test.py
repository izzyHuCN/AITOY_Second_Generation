from pathlib import Path as P
import csv,collections,sys,zipfile,hashlib,io,wave,numpy as np,json
from weak_guard import choose,recommend
q=P(__file__).resolve().parent;d=q.parent
sys.path.insert(0,str(d/'zcode-asr-007'))
import pipeline7 as p7
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
x=read(q/'quiet.csv')
cfg=json.loads((d/'zcode-analysis-011/PIPELINE.json').read_text())
src=P('<USER_HOME>/Documents/xwechat_files/[removed]/msg/file/2026-12')
outer=zipfile.ZipFile(src/'录音.zip')
archives={'S01':zipfile.ZipFile(src/'33f6e39befa9-5-S01.zip')}
for s in ['S02','S03','S04']:archives[s]=zipfile.ZipFile(io.BytesIO(outer.read(next(x for x in outer.namelist() if x.endswith(s+'.zip')))))
index={}
for r in read(d/'018_录音预审/train_candidate.csv')+read(d/'018_录音预审/dev.csv'):
 raw=archives[r['speaker']].read(r['file'])
 assert hashlib.sha256(raw).hexdigest()==r['sha256']
 with wave.open(io.BytesIO(raw)) as w:pcm=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2')
 _,diag=recommend(pcm,cfg,p7)
 index[r['id']]=(diag,r['speaker'])
print('trigger by speaker',collections.Counter(s for t,s in index.values() if t['trigger']))
with (q/'guard.csv').open('w',newline='',encoding='utf-8-sig') as f:
 w=csv.writer(f);w.writerow(['model','group','item','trigger','base','result','base_gate','gate'])
 it=iter(x);counts=collections.defaultdict(collections.Counter)
 for r in it:
  alt=next(it) if int(r['trigger']) else r
  assert (r['set'],r['id'])==(alt['set'],alt['id'])
  use=bool(int(r['trigger'])) and choose(float(r['peak']),float(r['p20']),int(r['frames']),int(alt['frames']))
  if r['set'] in ['weak115','S04']:
   diag=index[r['id']][0];assert diag['trigger']==use
   if int(r['trigger']):assert diag['base']==int(r['frames']) and diag['wide']==int(alt['frames'])
  t=alt if use else r
  w.writerow([r['model'],r['set'],r['id'],int(use),r['ok'],t['ok'],r['gate'],t['gate']])
  c=counts[r['model'],r['set']];c['n']+=1;c['fired']+=use
  if r['set']=='weak115':
   c['before']+=int(r['ok']);c['after']+=int(t['ok']);c['loss']+=int(r['ok']>t['ok']);c['wrong']+=int(t['gate']=='1' and t['ok']=='0')
 for k,v in counts.items():print(k,v)
