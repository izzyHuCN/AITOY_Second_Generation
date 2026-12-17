from guard_test import *
from weak_guard import recommend
sys.path.insert(0,str(d/'zcode-analysis-011'))
from adapter11 import FrozenAdapter,torch
torch.set_num_threads(2)
ad=FrozenAdapter()
old={r['id'] for r in x if r['set']=='weak115'}
v={r['编号']:r['意图'] for r in read(d.parent/'新版1000句审阅稿.csv')}
with (q/'extra.csv').open('w',newline='',encoding='utf-8-sig') as f:
 w=csv.writer(f);w.writerow('arm,id,speaker,seen,before,after,gate0,gate1'.split(','))
 for arm in ['p1401','p1402']:
  ad.model,_=p7.load_ctc(d/f'019/ZCode-A/runs/w19_{arm}_s200.pt',ad.device)
  seen={s['pcm_sha256'] for r in map(json.loads,(d/f'019/ZCode-A/logs/w19_{arm}.jsonl').open(encoding='utf8')) for s in r.get('ordered_samples',[])}
  for r in read(d/'018_录音预审/train_candidate.csv'):
   k=r['id']
   if k in old or not index[k][0]['trigger']:continue
   raw=archives[r['speaker']].read(r['file'])
   with wave.open(io.BytesIO(raw)) as g:pcm=np.frombuffer(g.readframes(g.getnframes()),dtype='<i2').copy()
   p7.read_wav=lambda path:pcm
   oks=[];gates=[]
   for conf in [cfg,recommend(pcm,cfg,p7)[0]]:
    ad.pipe=conf
    z=ad.transcribe('local',topk=3);oks.append(int(v[z['ranked'][0]['tid']]==v[k]))
    gates.append(int(z['decision']=='accept' and z['margin']>=.5))
   w.writerow([arm,k,r['speaker'],int(r['pcm_sha256'] in seen)]+oks+gates);f.flush()
