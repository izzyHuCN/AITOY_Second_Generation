import sys,pathlib;sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
"""Consume each iterator fully before pushing more samples."""
import torch
from stream import Stream

class Online:
    def __init__(self,fe,stats,model,history=False):
        self.front=Stream(fe,stats,history)
        self.model=model
        self.state=None

    def push(self,pcm,final=False):
        for i,x in self.front.push(pcm,final):
            with torch.inference_mode():
                y,self.state=self.model.chunk(x.reshape(1,40,1),self.state)
                assert y.size(1)==int(i%2==0)
            if i%2==0:
                yield i//2,i*160,y[0,0].clone()

if __name__=='__main__':
    from pathlib import Path
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from run import fe,enc,raw,history,O,np,error,save
    stats=torch.from_numpy(np.fromfile(O/'stats.f32',dtype='<f4').reshape(2,40))
    rows=[]
    with torch.inference_mode():
        for n in (0,256,400,511,512,32000):
            p=np.random.default_rng(43).integers(-32768,32768,n,dtype=np.int16)
            for h in (False,True):
                z=Online(fe,stats,enc,h)
                x=raw(p)
                ref=enc((history(x) if h else (x-stats[0])/(stats[1]+1e-5)).T[None])
                got=[]
                for pos in range(0,n,317):
                    for j,t,y in z.push(p[pos:pos+317]):
                        assert j==len(got) and t==j*320 and t+256<=min(n,pos+317)
                        got.append(y)
                pending=len(got)
                for j,t,y in z.push(p[:0],True):
                    assert j==len(got) and t==j*320
                    got.append(y)
                delta=error(torch.stack(got),ref[0])
                assert delta<1e-4
                rows.append(dict(samples=n,history=int(h),before_EOS=pending,after_EOS=len(got),max_delta=delta))
    save('adapter.csv',rows);print(max(r['max_delta'] for r in rows))


