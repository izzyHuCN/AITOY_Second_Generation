"""Budget-matched causal acoustic encoder prototype. Input is normalized log-mel, not PCM."""
import torch
from torch import nn
import torch.nn.functional as F

class Causal43(nn.Module):
    def __init__(self):
        super().__init__()
        self.conv1=nn.Conv1d(40,64,5,stride=2)
        self.conv2=nn.Conv1d(64,96,5)
        self.depth=nn.Conv1d(96,96,5,dilation=2,groups=96)
        self.down=nn.Conv1d(96,32,1)
        self.up=nn.Conv1d(32,96,1)
        self.gru=nn.GRU(96,96,batch_first=True)
        self.fc=nn.Linear(96,29)

    def forward(self,x):
        x=F.relu(self.conv1(F.pad(x,(4,0))))
        x=F.relu(self.conv2(F.pad(x,(4,0))))
        z=self.depth(F.pad(x,(8,0)))
        x=x+self.up(F.relu(self.down(z)))
        return self.fc(self.gru(x.transpose(1,2))[0])

    def chunk(self,x,state=None):
        if state is None:
            b=x.size(0)
            state=(x.new_zeros(b,40,4),x.new_zeros(b,64,4),x.new_zeros(b,96,8),x.new_zeros(1,b,96),0)
        a,b,c,h,phase=state
        ax=torch.cat((a,x),dim=2)
        a=ax[:,:,-4:].clone()
        ax=ax[:,:,phase:]
        phase=(phase+x.size(2))%2
        if ax.size(2)<5:
            return x.new_empty(x.size(0),0,29),(a,b,c,h,phase)
        bx=torch.cat((b,F.relu(self.conv1(ax))),dim=2)
        b=bx[:,:,-4:].clone()
        y=F.relu(self.conv2(bx))
        cx=torch.cat((c,y),dim=2)
        c=cx[:,:,-8:].clone()
        z=y+self.up(F.relu(self.down(self.depth(cx))))
        out,h=self.gru(z.transpose(1,2),h)
        return self.fc(out),(a,b,c,h,phase)


