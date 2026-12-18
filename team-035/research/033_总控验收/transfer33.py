from pathlib import Path
import sys,csv,wave,torch,numpy as np
q=Path(__file__).resolve().parent;d=q.parent
sys.path[:0]=[str(d/'027_总控验收'),str(d/'027/ZCode-A'),str(d/'032/ZCode-A'),str(d/'032_总控验收/public33')]
from screen27 import coarse,names
import logp_interface32 as api
import model_x1,frontend
c=api.core
torch.set_num_threads(1)
m=model_x1.CTCNet()
ck=torch.load(d/'033/ZCode-B/results/cloud/run/f5000.pt',map_location='cpu',weights_only=True)
assert ck['step']==5000
m.load_state_dict(ck['model']);m.eval()
assert all(list(c.ctcscore.encode(t))==list(frontend.encode(t)) for t in c.lib)
rows=list(csv.DictReader((q/'paired.csv').open(encoding='utf-8-sig')))
with torch.inference_mode(),(q/'transfer.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow('speaker pcm id top hit exact'.split())
 for x in rows:
  k=x['pcm']
  with wave.open(str(d/'033/Harness-A/blind_audio'/f'{k}.wav')) as a:pcm=np.frombuffer(a.readframes(a.getnframes()),dtype='<i2').copy()
  lp=api.acoustic_logp(m,pcm)
  order,_=coarse(lp.numpy());keep=order[:32]
  raw=c.ctcscore.batch_scores(lp,[c.lib[i] for i in keep],'cpu')[0].astype(float)
  top=names[keep[(raw/c.lens[keep]).argmax()]]
  hit=all(c.v[top][j]==c.v[x['id']][j] for j in ['意图','英文回答'])
  w.writerow([x['speaker'],k,x['id'],top,int(hit),int(top==x['id'])])
res=list(csv.DictReader((q/'transfer.csv').open(encoding='utf-8-sig')))
print(len(res),sum(int(x['hit']) for x in res),sum(int(x['exact']) for x in res))
