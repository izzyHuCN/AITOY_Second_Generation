import torch
import numpy as np
from torch.nn import functional as F

class Stream:
    """16 kHz mono int16. Yield (frame index, feature) without retaining caller blocks."""
    def __init__(self,fe,stats,history=False):
        self.window=F.pad(fe._WIN,(56,56))
        self.bank=fe._FB
        self.buf=np.zeros(512,np.int16)
        self.fill=256
        self.total=self.index=0
        self.stats=stats if not history else None
        self.hist=torch.empty(100,40) if history else None
        self.closed=False

    def _emit(self):
        s=torch.fft.rfft(torch.from_numpy(self.buf).float()/32768*self.window)
        x=torch.log(self.bank@(s.real.square()+s.imag.square())+1e-6)
        i=self.index
        if self.hist is not None:
            self.hist[i%100]=x
            y=self.hist[:min(i+1,100)].double()
            x=((y[i%100]-y.mean(0))/(y.std(0,correction=0)+1e-5)).float()
        elif self.stats is not None:
            x=(x-self.stats[0])/(self.stats[1]+1e-5)
        self.index+=1
        self.buf[:352]=self.buf[160:]
        self.fill=352
        return i,x

    def push(self,pcm,final=False):
        if self.closed:raise RuntimeError('closed')
        if pcm.ndim!=1 or pcm.dtype!=np.int16:raise ValueError('mono int16')
        self.total+=len(pcm)
        while len(pcm):
            n=min(512-self.fill,len(pcm))
            self.buf[self.fill:self.fill+n]=pcm[:n]
            self.fill+=n
            pcm=pcm[n:]
            if self.fill==512:yield self._emit()
        if final:
            self.closed=True
            while self.index<=max(400,self.total)//160:
                self.buf[self.fill:]=0
                yield self._emit()

