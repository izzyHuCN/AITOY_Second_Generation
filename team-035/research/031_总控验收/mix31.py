"""Fixed 50:50 parameter interpolation, no fitting or checkpoint export."""
from pathlib import Path
import sys,torch,csv,numpy as np
q=Path(__file__).resolve().parent;d=q.parent;z=d/'031/ZCode-A'
sys.path[:0]=[str(d/'027_总控验收'),str(d/'027/ZCode-A')]
from screen27 import coarse,names,read
import eval27 as e
core=e.E23.core
torch.set_num_threads(1)
assert names==[core.lookup[x] for x in core.lib]
cache={p.name:p for p in (z/'evalcache').glob('*.npy')}
with torch.inference_mode(),(q/'mix.csv').open('w',encoding='utf-8-sig',newline='') as file:
 w=csv.writer(file);w.writerow('fold group id pcm top hit exact action'.split())
 for s in ['S01','S02','S03','S04']:
  ap=d/('020/Codex/cached/redo/p1401_s400.pt' if s=='S04' else f'022/ZCode-A/runs/{s}_1401_s400.pt')
  m,a=e.E24.strict_load(ap,'cpu');_,b=e.E24.strict_load(z/f'runs/BAL_{s}_1401_s400.pt','cpu')
  assert a['init_sha256']==b['init_sha256']
  m.load_state_dict({k:(v+b['model'][k])*.5 for k,v in a['model'].items()},strict=True);m.eval()
  for part in [s,'regression']:
   rows=read(z/f'EVAL31_BAL_{s}_1401_{part}.csv')
   for x in rows:
    key=x['pcm_sha256']+'__06ba6c1b4ce7c054__'+str(float(x['config_floor']))+'.npy'
    lp=e.forward(m,torch.from_numpy(np.load(cache[key])))
    order,_=coarse(lp.numpy());keep=order[:32]
    raw=core.ctcscore.batch_scores(lp,[core.lib[i] for i in keep],'cpu')[0].astype(float)
    L=core.lens[keep];score=raw/L;i,j=np.argsort(-score)[:2]
    t,u=names[keep[i]],names[keep[j]]
    ids=lp.argmax(-1).unique_consecutive();ids=ids[ids!=0]
    free=-float(torch.nn.functional.ctc_loss(lp[:,None,:],ids,torch.tensor([len(lp)]),torch.tensor([len(ids)]),reduction='sum'))
    _,act,_=core.action(lp,t,u,float(score[i]-score[j]),float(raw[i]/len(lp)),float((free-raw[i])/L[i]),float(score[i]))
    hit=int(core.v[t]['意图']==x['ref_intent'] and core.v[t]['英文回答'].strip()==x['ref_answer'].strip())
    w.writerow([s,x['set'],x['id'],x['pcm_sha256'],t,hit,int(t==x['ref_v']),act])
   file.flush();print(s,part,flush=True)
