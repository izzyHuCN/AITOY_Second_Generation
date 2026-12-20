"""No downloads or user data. Exercise paired views, CTC gradients and frozen layers."""
from domain80 import Net, wave, train_arm, torch, np
if not __debug__:raise RuntimeError('Assertions required')
torch.set_num_threads(1)
torch.manual_seed(80)
t=Net('B').eval()
before={k:v.clone() for k,v in t.state_dict().items()}
y=(np.sin(np.arange(16000)*0.05)*10000).astype('<i2')
for mode in ('clean','weak','pulse','color'):
    a=wave(y,mode,805)
    assert a.dtype==y.dtype and np.array_equal(a,wave(y,mode,805))
    assert (np.array_equal(a,y))==(mode=='clean')
    assert (len(a)>len(y))==(mode=='pulse')
clean=[(i,i,torch.randn(n,40),[3,4,1,7],[8,11,9]) for i,n in enumerate([60,71,95])]
alt=[(i,g,x*.35,c,p)for i,g,x,c,p in clean]
heads=[]
for arm in ('C','A'):
    m,log=train_arm(t,[(clean,alt)],arm)
    assert len(log)==1 and log[0][2]>0
    assert all(torch.equal(t.state_dict()[k],v)for k,v in before.items())
    for k,v in m.state_dict().items():
        if k.startswith('conv'):assert torch.equal(v,before[k])
    assert not torch.equal(m.phone.weight,t.phone.weight)
    assert not torch.equal(m.fc.weight,t.fc.weight)
    heads.append(m.phone.weight.detach().clone())
assert not torch.equal(*heads)
print('PASS: synthetic views, CTC, teacher and frozen encoder')
