"""Top-32 coverage and fixed candidate rescoring on existing development data only."""
from pathlib import Path
import sys,csv,torch
here=Path(__file__).resolve().parent;root=here.parent
sys.path[:0]=[str(root/'027_总控验收'),str(root/'027/ZCode-A')]
from screen27 import coarse,names,np,read
import eval27 as e
core=e.E23.core;torch.set_num_threads(1)
assert [core.lookup[x] for x in core.lib]==names
def truth(i):
 v=core.v[i];return v['意图'],v['英文回答'].strip()
def feat(x):
 c,info=e.E23.recommend(x['pcm'],core.cfg,core.P7)
 if not info.get('trigger') or info['peak']>=.04:c=core.cfg
 return core.P7.process(x['pcm'],c)['feat']
def rank(lp,power,raw,L,keep,free):
 score=raw/L**power
 i,j=np.argsort(-score)[:2]
 t,u=names[keep[i]],names[keep[j]]
 m=float(score[i]-score[j])/L[i]**(1-power)
 _,act,_=core.action(lp,t,u,m,float(raw[i]/len(lp)),float((free-raw[i])/L[i]),float(raw[i]/L[i]))
 return t,act
reg=e.E23.sets_regression()
with torch.inference_mode(),(here/'diagnostics.csv').open('w',newline='',encoding='utf-8-sig') as file:
 w=csv.writer(file)
 w.writerow('speaker seed group id pcm base p75 act0 act1 hit0 hit1 answer_rank exact_rank'.split())
 for s in ['S01','S02','S03','S04']:
  items=e.human_items(s)+reg
  features=[feat(x) for x in items]
  for seed in [1401,1402]:
   model,_=e.E24.strict_load(root/(f'020/Codex/cached/redo/p{seed}_s400.pt' if s=='S04' else f'022/ZCode-A/runs/{s}_{seed}_s400.pt'))
   refs={(x['set'],x['pcm_sha256']):x for sub in ['target','reg'] for x in read(root/f'028/ZCode-A/eval28/STRESS28_022F_{s}_{seed}_{sub}.csv')}
   assert len(refs)==len(items)==414
   for x,f in zip(items,features):
    y=refs[x['set'],x['pcm_sha256']]
    lp=e.forward(model,f);order,_=coarse(lp.numpy());keep=order[:32]
    raw=core.ctcscore.batch_scores(lp,[core.lib[i] for i in keep],'cpu')[0].astype(float)
    ids=lp.argmax(-1).unique_consecutive();ids=ids[ids!=0]
    free=-float(torch.nn.functional.ctc_loss(lp[:,None,:],ids,torch.tensor([len(lp)]),torch.tensor([len(ids)]),reduction='sum'))
    L=core.lens[keep];t,a=rank(lp,1.,raw,L,keep,free);u,b=rank(lp,.75,raw,L,keep,free)
    assert (t,a)==(y['ref_cand1'],y['ref_new']),(x['id'],t,a,y['ref_cand1'],y['ref_new'])
    gold=truth(x['ref_v']) if x['ref_v'] else (x.get('intent'),(x.get('answer') or '').strip())
    cand=[names[keep[i]] for i in np.argsort(-(raw/L)) if np.isfinite(raw[i])]
    ar=next((i+1 for i,n in enumerate(cand) if truth(n)==gold),0)
    er=cand.index(x['ref_v'])+1 if x['ref_v'] in cand else 0
    if x['set'] in ('oos50','public100'):
     assert y['ref_equiv']=='NA' and truth(t)!=gold
    else:assert int(truth(t)==gold)==int(y['ref_equiv'])
    w.writerow([s,seed,x['set'],x['id'],x['pcm_sha256'],t,u,a,b,int(truth(t)==gold),int(truth(u)==gold),ar,er])
   file.flush();print(s,seed,flush=True)
