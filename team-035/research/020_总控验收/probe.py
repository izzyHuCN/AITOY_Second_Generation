from gate import *
import sys,numpy as np,torch
sys.path[:0]=[str(d/'zcode-analysis-011'),str(r)]
from adapter11 import P7,ctcscore,FrozenAdapter
from weak_guard import recommend
torch.set_num_threads(1)
a=d/'019/ZCode-A'
def path(arm,step):
 if arm.startswith('k') and step==200:return a/'runs'/f'w19b_{arm}_s200.pt'
 return c/'cached'/('redo' if arm[0]=='p' else 'runs')/f'{arm}_s{step}.pt'
def dump(name,rows):
 with (q/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
@torch.inference_mode()
def audit():
 ad=FrozenAdapter();out=[];h=d/'018/Harness-A'
 for x,y in zip(read(h/'LOCAL_LISTEN_SHORTLIST.csv'),read(q/'human12.csv'),strict=True):
  assert x['id']==y['id']
  pcm=P7.read_wav(str(h/x['audio_relpath']))
  cfg,info=recommend(pcm,ad.pipe,P7)
  lab=ctcscore.encode(x['text']);need=len(lab)+ctcscore.label_repeats(lab)
  frames=[(len(P7.process(pcm,z)['feat'])+1)//2 for z in (ad.pipe,cfg)]
  out.append(dict(**y,need=need,T0=frames[0],T1=frames[1],trigger=info['trigger']))
  print(x['id'],need,frames,flush=True)
 dump('frame12.csv',out)
@torch.inference_mode()
def probe():
 feats={}
 for k in ref:
  with np.load(a/'data/eval_feat32'/(k+'__06ba6c1b4ce7c054.npz')) as z:feats[k]=torch.from_numpy(z['f']).T.unsqueeze(0)
 out=[]
 for arm in ['p1401','p1402','k1401','k1402']:
  for step in [400,200]:
   name=f'{arm}_{step}';src=c/(name+'.csv')
   rows=read(src if src.exists() else r/('w19b_'+arm+'.csv'))
   m,_=P7.load_ctc(path(arm,step),'cpu');m.eval()
   for x in rows:
    k=x['pcm_sha256'];lp=m(feats[k])[0].log_softmax(-1);T=len(lp)
    ids=lp.argmax(-1).unique_consecutive();ids=ids[ids!=0]
    raw=-float(torch.nn.functional.ctc_loss(lp[:,None,:],ids,torch.tensor([T]),torch.tensor([len(ids)]),reduction='sum'))
    L=len(ctcscore.encode(v[x['top1_tid']]['英文说法']))
    top=torch.tensor(ctcscore.encode(v[x['top1_tid']]['英文说法']))
    score=-float(torch.nn.functional.ctc_loss(lp[:,None,:],top,torch.tensor([T]),torch.tensor([L]),reduction='sum'))
    assert abs(score/T-float(x['spf']))<.00011
    x['spf']=score/T
    out.append(dict(arm=name,pcm=k,regret=(raw-float(x['spf'])*T)/L,greedy=ctcscore.greedy(lp),frames=T))
   print(name,flush=True)
 dump('acoustic.csv',out)
if __name__=='__main__':audit();probe()
