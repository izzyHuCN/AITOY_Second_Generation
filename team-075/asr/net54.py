"""Phone/letter CTC. Identical char initialization. C adds an identity-initialized residual."""
import torch
from torch import nn
import torch.nn.functional as F
from torch.nn.utils.rnn import pack_padded_sequence,pad_packed_sequence
ARMS=('A','B','C','D','F')
class Net(nn.Module):
    def __init__(self,arm):
        super().__init__()
        self.arm=arm
        self.conv1=nn.Conv1d(40,64,5,2,2)
        self.conv2=nn.Conv1d(64,96,5,1,2)
        self.gru=nn.GRU(96,256,bidirectional=True,batch_first=True)
        self.fc=nn.Linear(512,29)
        self.phone=nn.Linear(512,41)
        if arm=='C':
            self.adapter=nn.Sequential(nn.Conv1d(96,96,7,padding=6,dilation=2,groups=96),
                  nn.Conv1d(96,144,1),nn.SiLU(),nn.Conv1d(144,96,1))
            nn.init.zeros_(self.adapter[-1].weight)
            nn.init.zeros_(self.adapter[-1].bias)
        if arm=='F':
            self.requires_grad_(False)
            self.phone.requires_grad_(True)
    def forward(self,x,lens=None):
        x=F.relu(self.conv1(x))
        if lens is not None:
            mask=(torch.arange(x.shape[2],device=x.device)[None,:]<lens.to(x.device)[:,None])[:,None,:]
            x=x*mask
        x=F.relu(self.conv2(x))
        if lens is not None:x=x*mask
        if self.arm=='C':
            x=x+self.adapter(x)
            if lens is not None:x=x*mask
        x=x.transpose(1,2)
        if lens is None:z=self.gru(x)[0]
        else:
            pack=pack_padded_sequence(x,lens,batch_first=True,enforce_sorted=False)
            z=pad_packed_sequence(self.gru(pack)[0],batch_first=True)[0]
        return self.fc(z),self.phone(z.detach() if self.arm in ('A','F') else z)
def loss(net,x,t,chars,phones):
    y,p=net(x,t)
    def cost(z,labels):
        s,n=labels
        v=F.ctc_loss(z.log_softmax(-1).transpose(0,1),s,t,n,reduction='none')
        keep=n>0
        v=v.masked_fill(~keep.to(z.device),0.)
        if net.arm=='D':
            return (v/n.clamp_min(1).to(v.device)).sum()*n.sum().to(v.device)/keep.sum().clamp_min(1).to(v.device)
        return v.sum()
    return cost(y,chars),cost(p,phones)
