"""Widen packed CTCNet while preserving old logits at initialization."""
import torch
@torch.no_grad()
def widen(src,dst,zero_control=False):
 assert src.h<dst.h and src.c1<dst.c1 and src.c2<dst.c2
 assert src.s1==dst.s1 and src.s2==dst.s2
 a,b,h,H=src.c1,src.c2,src.h,dst.h
 if zero_control:
  for p in dst.parameters():p.zero_()
 dst.conv1.weight[:a].copy_(src.conv1.weight)
 dst.conv1.bias[:a].copy_(src.conv1.bias)
 dst.conv2.weight[:b].zero_()
 dst.conv2.weight[:b,:a].copy_(src.conv2.weight)
 dst.conv2.bias[:b].copy_(src.conv2.bias)
 for name,x in src.gru.named_parameters():
  y=getattr(dst.gru,name)
  for gate in range(3):
   block=y[gate*H:gate*H+h]
   block.zero_()
   old=x[gate*h:(gate+1)*h]
   if x.ndim==1:block.copy_(old)
   else:block[:,:x.size(1)].copy_(old)
 dst.fc.weight.zero_()
 for direction in range(2):
  dst.fc.weight[:,direction*H:direction*H+h].copy_(src.fc.weight[:,direction*h:(direction+1)*h])
 dst.fc.bias.copy_(src.fc.bias)
 return dst
def build_candidate(src,model_module,seed):
 # Caller supplies the loaded X1. Do not move the data sampling RNG.
 with torch.random.fork_rng(devices=[]):
  torch.random.default_generator.manual_seed(seed)
  return widen(src,model_module.build('c250k'))
if __name__=='__main__':
 from pathlib import Path
 import json,sys,hashlib
 q=Path(__file__).resolve().parent;d=q.parent
 sys.path.insert(0,str(d/'013/ZCode-A/trainpkg_v3'))
 import model2
 torch.set_num_threads(1)
 ck=d/'zcode-training-010/runs/ctc9_X1.pt'
 assert hashlib.sha256(ck.read_bytes()).hexdigest()=='b5c0d286f520a5b5db2a4144cf6383e3cbb4e09fc1beb293f2d07fe22822fb82'
 src=model2.build();src.load_state_dict(torch.load(ck,map_location='cpu',weights_only=True)['model'])
 torch.manual_seed(24)
 x=torch.randn(3,40,165);lengths=[165,124,83]
 for i,n in enumerate(lengths):x[i,:,n:]=0
 expected=src(x,lengths).detach()
 out=[]
 for seed in [1401,1402]:
  for control in [True,False]:
   state=torch.get_rng_state()
   m=build_candidate(src,model2,seed)
   assert torch.equal(state,torch.get_rng_state())
   if control:widen(src,m,True)
   err=(m(x,lengths)-expected).abs().max().item()
   assert err<1e-4,err
   opt=torch.optim.AdamW(m.parameters(),lr=1e-4)
   grad=[]
   for _ in range(2):
    opt.zero_grad()
    lp=m(x,lengths).log_softmax(-1).transpose(0,1)
    loss=torch.nn.functional.ctc_loss(lp,torch.arange(1,13).view(3,4),torch.tensor([83,62,42]),torch.tensor([4]*3))
    assert torch.isfinite(loss)
    loss.backward()
    def g(t):return float(t.norm())
    grad.append(dict(conv1=g(m.conv1.weight.grad[src.c1:]),conv2=g(m.conv2.weight.grad[src.c2:]),gru=g(m.gru.weight_ih_l0.grad.view(3,m.h,-1)[:,src.h:]),reverse=g(m.gru.weight_ih_l0_reverse.grad.view(3,m.h,-1)[:,src.h:]),fc=g(m.fc.weight.grad.reshape(29,2,m.h)[:,:,src.h:])))
    torch.nn.utils.clip_grad_norm_(m.parameters(),5)
    opt.step()
   assert all((x==0 if control else x>0) for x in grad[-1].values())
   out.append(dict(seed=seed,zero=control,params=sum(p.numel() for p in m.parameters()),max_abs=err,grad=grad))
   print(seed,control,err,grad[-1])
 (q/'widen_test.json').write_text(json.dumps(out,indent=2),encoding='utf8')
