from encoder import Causal43
import torch
import torch.nn.functional as F
class Look(Causal43):
    def forward(self,x,lengths=None):
        if lengths is not None:
            t=torch.as_tensor(lengths)
            x=x.masked_fill(torch.arange(x.shape[-1])[None,None,:]>=t[:,None,None],0.)
        x=F.relu(self.conv1(F.pad(x,(4,0))))
        y=F.relu(self.conv2(F.pad(x,(4,0))))
        if lengths is not None:
            y=y.masked_fill(torch.arange(y.shape[-1])[None,None,:]>=((t+1)//2)[:,None,None],0.)
        z=self.depth(F.pad(y,(4,4)))
        z=y+self.up(F.relu(self.down(z)))
        return self.fc(self.gru(z.transpose(1,2))[0])

    def chunk(self,x,state=None,final=False):
        if state is None:
            state=(x.new_zeros(1,40,4),x.new_zeros(1,64,4),x.new_zeros(1,96,4),x.new_zeros(1,1,96),0)
        a,b,c,h,phase=state
        ax=torch.cat((a,x),2)
        a=ax[:,:,-4:].clone()
        ax=ax[:,:,phase:]
        phase=(phase+x.size(2))%2
        if ax.size(2)>=5:
            bx=torch.cat((b,F.relu(self.conv1(ax))),2)
            b=bx[:,:,-4:].clone()
            c=torch.cat((c,F.relu(self.conv2(bx))),2)
        if final:c=F.pad(c,(0,4))
        if c.size(2)<9:
            return x.new_empty(1,0,29),(a,b,c,h,phase)
        z=c[:,:,4:-4]+self.up(F.relu(self.down(self.depth(c))))
        out,h=self.gru(z.transpose(1,2),h)
        return self.fc(out),(a,b,c[:,:,-8:].clone(),h,phase)

