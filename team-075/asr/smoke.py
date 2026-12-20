"""No downloads or private assets. Random input tests gradients, not recognition."""
import torch, copy
from recipe import objective
from net54 import Net
if not __debug__:raise RuntimeError('Assertions required')
torch.set_num_threads(1)
torch.manual_seed(75)
s=Net('B').eval().requires_grad_(False)
batch=[(i,i,torch.randn(n,40),[3,4,1,7],[8,11,9]) for i,n in enumerate([60,71,95])]
for arm in ('A','B','D'):
 m=copy.deepcopy(s).train()
 m.phone.requires_grad_(True)
 if arm!='D':
    m.fc.requires_grad_(True)
    m.gru.requires_grad_(True)
 opt=torch.optim.AdamW([p for p in m.parameters() if p.requires_grad],lr=1.1e-4,foreach=False)
 loss,terms=objective(m,s,batch,'cpu',75 if arm=='B' else 0)
 assert loss.isfinite()
 loss.backward()
 torch.nn.utils.clip_grad_norm_(m.parameters(),1.,error_if_nonfinite=True)
 opt.step()
 assert not torch.equal(m.phone.weight,s.phone.weight)
 if arm=='D':assert all(torch.equal(t,s.state_dict()[n])for n,t in m.state_dict().items() if not n.startswith('phone.'))
 print(arm,'gradient check passed')
