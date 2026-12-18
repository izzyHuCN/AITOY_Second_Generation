from screen27 import *
import sys,torch
sys.path.insert(0,str(z))
import eval27 as e
core=e.E23.core
torch.set_num_threads(1)
assert [core.lookup[x] for x in core.lib]==names
old=core.ctcscore.batch_scores
def fast(lp,words,dev):
 if words is not core.lib:return old(lp,words,dev)
 order,_=coarse(lp.numpy())
 keep=order[:32]
 out=np.full(1000,-np.inf,np.float32)
 out[keep]=old(lp,[words[j] for j in keep],dev)[0]
 return (out,)
core.ctcscore.batch_scores=fast
out=[]
def getfeat(x):
 cfg,inf=e.E23.recommend(x['pcm'],core.cfg,core.P7)
 if not inf.get('trigger') or inf['peak']>=.04:cfg=core.cfg
 return core.P7.process(x['pcm'],cfg)['feat']
reg=e.E23.sets_regression()
assert len(reg)==214
with torch.inference_mode():
 for sp in ['S02','S04']:
  samples=e.human_items(sp)+reg
  features=[getfeat(x) for x in samples]
  for seed in [1401,1402]:
   for arm in 'AB':
    tag=f'{arm}_{sp}_{seed}'
    model,_=e.E24.strict_load(z/f'runs/{tag}_s400.pt')
    ref={(x['set'],x['pcm_sha256']):x for suf in ('','_reg') for x in read(z/f'EVAL27_{tag}{suf}.csv') if x['kind']=='chosen'}
    assert len(ref)==414
    for x,f in zip(samples,features):
     lp=e.forward(model,f)
     pred=e.E23.score_lp(lp,x['ref_v'],x['intent'],x['answer'])
     y=ref[x['set'],x['pcm_sha256']]
     diff=[pred['cand'+k]!=y['cand'+k] for k in '123']
     out.append(dict(model=tag,group=x['set'],id=x['id'],pcm=x['pcm_sha256'],first=int(diff[0]),top2=int(any(diff[:2])),top3=int(any(diff)),action=int(y['new']!=pred['new']),old=y['new'],new=pred['new'],src=y['cand1'],dst=pred['cand1']))
    dump('shortlist32.csv',out)
    print(tag,len(out),[sum(x[k] for x in out) for k in ['first','top2','top3','action']],flush=True)

