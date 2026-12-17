from pathlib import Path
import sys,csv,torch
here=Path(__file__).resolve().parent;root=here.parent
sys.path[:0]=[str(root/'027_总控验收'),str(root/'027/ZCode-A')]
from screen27 import coarse,names,np,read,dump
import eval27 as e
core=e.E23.core;torch.set_num_threads(1)
assert [core.lookup[x] for x in core.lib]==names
a=[];lk=core.lens
def truth(i):
 v=core.v[i];return v['意图'],v['英文回答'].strip()
def write():
 with (here/'rerank.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=a[0]);w.writeheader();w.writerows(a)
with torch.inference_mode():
 for s in ['S01','S02','S03','S04']:
  items=e.human_items(s)
  features=[]
  for x in items:
   pcm=x['pcm'];cfg,info=e.E23.recommend(pcm,core.cfg,core.P7)
   if not info.get('trigger') or info['peak']>=.04:cfg=core.cfg
   features.append(core.P7.process(pcm,cfg)['feat'])
  for seed in [1401,1402]:
   ck=root/(f'020/Codex/cached/redo/p{seed}_s400.pt' if s=='S04' else f'022/ZCode-A/runs/{s}_{seed}_s400.pt')
   m,_=e.E24.strict_load(ck)
   refs={x['pcm_sha256']:x for x in read(root/f'028/ZCode-A/eval28/STRESS28_022F_{s}_{seed}_target.csv')}
   for item,f in zip(items,features):
    lp=e.forward(m,f);order,_=coarse(lp.numpy());keep=order[:32]
    raw=core.ctcscore.batch_scores(lp,[core.lib[i] for i in keep],'cpu')[0].astype(float)
    ids=lp.argmax(-1).unique_consecutive();ids=ids[ids!=0]
    free=-float(torch.nn.functional.ctc_loss(lp[:,None,:],ids,torch.tensor([len(lp)]),torch.tensor([len(ids)]),reduction='sum'))
    L=lk[keep];orig=refs[item['pcm_sha256']]
    row=dict(sp=s,seed=seed,id=item['id'],pcm=item['pcm_sha256'],ref_action=orig['ref_new'],frames=len(lp))
    for label,score in [('base',raw/L),('raw',raw),('sqrt',raw/np.sqrt(L)),('p75',raw/L**.75),('free', (raw-free)/L),('free50',(raw-free)/np.sqrt(L)),('free75',(raw-free)/L**.75)]:
     top=names[keep[score.argmax()]]
     if label=='base':assert top==orig['ref_cand1']
     row[label]=top
     row[label+'_ok']=int(truth(top)==truth(item['id']))
    a.append(row)
   print(s,seed,len(a),[sum(x[k+'_ok'] for x in a[-200:]) for k in ['base','raw','sqrt','p75','free','free50','free75']],flush=True)
   write()
