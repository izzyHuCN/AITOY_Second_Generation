from pathlib import Path
import sys,csv,wave,torch,numpy as np,collections,hashlib
q=Path(__file__).resolve().parent;d=q.parent
sys.path[:0]=[str(d/'027_总控验收'),str(d/'027/ZCode-A'),str(d/'032/ZCode-A'),str(d/'032_总控验收/public33')]
from screen27 import coarse,names
import logp_interface32 as api
import model_x1,frontend
c=api.core
torch.set_num_threads(1)
m=model_x1.CTCNet()
ck=torch.load(d/'034/ZCode-B/results/cloud/run/f20000.pt',map_location='cpu',weights_only=True)
m.load_state_dict(ck['model']);m.eval()
assert all(list(c.ctcscore.encode(t))==list(frontend.encode(t)) for t in c.lib)
ref={x['pcm']:x for x in csv.DictReader((d/'034/ZCode-B/results/TRANSFER_034_ROWS.csv').open(encoding='utf-8-sig')) if x['step']=='20000'}
def truth(v):return (c.v[v]['意图'],c.v[v]['英文回答'].strip())
items=[x for s in ['S01','S02','S03','S04'] for x in api.E27.human_items(s)]+api.E23.sets_regression()
with torch.inference_mode(),(q/'replay20.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow('group pcm id top hit exact action free_text second margin spf regret'.split())
 for x in items:
  k=hashlib.sha256(x['pcm'].tobytes()).hexdigest()
  lp=api.acoustic_logp(m,x['pcm'])
  order,_=coarse(lp.numpy());keep=order[:32]
  raw=c.ctcscore.batch_scores(lp,[c.lib[i] for i in keep],'cpu')[0].astype(float)
  L=c.lens[keep];score=raw/L;i,j=np.argsort(-score)[:2]
  t,u=names[keep[i]],names[keep[j]]
  ids=lp.argmax(-1).unique_consecutive();ids=ids[ids!=0]
  free=-float(torch.nn.functional.ctc_loss(lp[:,None,:],ids,torch.tensor([len(lp)]),torch.tensor([len(ids)]),reduction='sum'))
  _,act,_=c.action(lp,t,u,float(score[i]-score[j]),float(raw[i]/len(lp)),float((free-raw[i])/L[i]),float(score[i]))
  if x['set'].startswith('S'):assert ref[k]['top']==t
  gold=truth(x['ref_v']) if x['ref_v'] else (x.get('intent'),(x.get('answer') or '').strip())
  w.writerow([x['set'],k,x['id'],t,int(truth(t)==gold),int(t==x['ref_v']),act,c.ctcscore.greedy(lp),u,float(score[i]-score[j]),float(raw[i]/len(lp)),float((free-raw[i])/L[i])])
res=list(csv.DictReader((q/'replay20.csv').open(encoding='utf-8-sig')))
for g in sorted(set(x['group'] for x in res)):
 b=[x for x in res if x['group']==g]
 print(g,len(b),sum(int(x['hit']) for x in b),collections.Counter(x['hit'] for x in b if x['action']=='confirm'))
