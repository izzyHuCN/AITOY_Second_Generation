"""080 augmentation and training kernel. No recordings, checkpoint or device access."""
from pathlib import Path
import sys, copy
import torch
import numpy as np
from torch.nn import functional as F
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'team-075/asr'))
from recipe import objective
from net54 import Net

def wave(y,kind,seed,test=False):
    a=y.astype('f8');rng=np.random.default_rng(seed)
    if kind=='weak':a*=.22 if test else rng.uniform(.18,.45)
    elif kind=='pulse':
        pause=2240 if test else int(rng.integers(1300,3300));n=320 if test else int(rng.integers(200,540))
        amp=5500 if test else rng.uniform(2500,6200)
        a=np.concatenate((np.zeros(320),rng.standard_normal(n)*np.hanning(n)*amp,np.zeros(pause),a))
    elif kind=='color':
        # AR(1) approximation, fixed 8 dB test SNR.
        coeff=.94 if test else rng.uniform(.84,.96);snr=8 if test else rng.uniform(7,18)
        v=np.convolve(rng.standard_normal(len(a)),coeff**np.arange(128),'same')
        a+=v*(np.sqrt(np.mean(a*a))*10**(-snr/20)/np.std(v))
    else:assert kind=='clean'
    return np.rint(a).clip(-32768,32767).astype('<i2')
def ctc_pair(net,b):
    x=torch.nn.utils.rnn.pad_sequence([q[2].float()for q in b],batch_first=True).transpose(1,2)
    lens=torch.tensor([(len(q[2])+1)//2 for q in b])
    losses=[]
    for i,u in enumerate(net(x,lens)):
        labels=[z[3+i]for z in b]
        l=torch.tensor(list(map(len,labels)))
        ctc=F.ctc_loss(u.log_softmax(-1).transpose(0,1).contiguous(),torch.tensor(sum(labels,[])),lens,l,reduction='none')
        losses.append((ctc/l).mean())
    return .25*losses[0]+.33*losses[1]
def train_arm(t,batches,arm):
    """Frozen teacher, matched pairs of clean/perturbed batches. Train only GRU and heads."""
    assert arm in ('C','A')
    t.eval().requires_grad_(False)
    m=copy.deepcopy(t).train()
    for mod in [m.gru,m.fc,m.phone]:mod.requires_grad_(True)
    opt=torch.optim.AdamW([dict(params=m.gru.parameters(),lr=4e-5),dict(params=list(m.fc.parameters())+list(m.phone.parameters()),lr=9e-5)],weight_decay=.01,foreach=False)
    logs=[]
    for step,(clean,alt)in enumerate(batches,1):
        opt.zero_grad(set_to_none=True)
        ref,terms=objective(m,t,clean,'cpu',0)
        loss=.5*(ref+ctc_pair(m,alt if arm=='A'else clean))
        assert loss.isfinite();loss.backward()
        gn=torch.nn.utils.clip_grad_norm_(m.parameters(),1.,error_if_nonfinite=True);opt.step()
        logs.append([step,loss.item(),gn.item()])
    return m,logs
