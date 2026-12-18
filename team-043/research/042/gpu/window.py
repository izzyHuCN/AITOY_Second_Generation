"""16 kHz signed 16-bit, half-open bounds. No audio I/O or learned parameters."""
import numpy as np
def energy(x):
 n=len(x)//320
 v=x[:n*320].astype(np.float64).reshape(-1,320)/32768.
 return np.sqrt((v*v).mean(axis=1)).astype(np.float32)
def frames(a,b):
 return 1+max(b-a,400)//160
def inspect(x):
 e=energy(x);n=len(x)
 peak=float(e.max());p20=float(np.percentile(e.astype(float),20))
 def bounds(floor):
    hit=np.flatnonzero(e>max(floor,.08*peak))
    if not len(hit):return 0,n
    return max(0,int(hit[0])*320-1600),min(n,int(hit[-1]+1)*320+1600)
 base=bounds(.02);wide=bounds(.005)
 t=lambda a:(frames(*a)+1)//2
 use=peak<.04 and p20<.005 and 2*t(wide)>=3*t(base)
 p7=wide if use else base
 return e,p20,peak,p7,use
def variants(x):
 e,p20,peak,p7,wide=inspect(x)
 a,b=p7
 out={'p7':p7,'adaptive':p7,'guard':p7}
 note=dict(peak=peak,p20=p20,wide=int(wide),reason='low_or_short',left=0,right=0)
 if wide or peak<.04 or p20<.005 or peak<4*p20:
    return out,note
 # Unprotected noise-relative threshold for comparison only.
 threshold=max(.02,.08*peak,3*p20)
 hot=np.flatnonzero(e>threshold)
 if len(hot):
    out['adaptive']=(max(0,int(hot[0])*320-1600),min(len(x),int(hot[-1]+1)*320+1600))
 if len(x)<64000 or b-a<len(x)*.8 or np.count_nonzero(e>=.04)<5:return out,note
 # Guard only removes an isolated 1-2 frame event in the first/last 300 ms.
 # A sustained weaker region prevents it from moving past low-energy speech.
 def side(v):
    active=np.flatnonzero(v>max(.02,.08*peak))
    if len(active)<6 or active[0]>=15:return 0
    i=int(active[0])
    weak=v>min(.02,1.55*p20)
    j=i
    while j<len(v) and weak[j]:j+=1
    if j-i>2 or np.any(weak[:i]) or np.any(weak[j:j+15]):return 0
    later=np.flatnonzero(weak[j:])
    if not len(later):return 0
    onset=j+int(later[0])
    if onset<j+20 or np.count_nonzero(v[onset:]>threshold)<5:return 0
    # 600 ms retained before the first weaker frame; no inner splits.
    return max(0,onset-30)*320
 first=side(e);last=side(e[::-1])
 aa=max(a,first);bb=min(b,len(x)-last)
 if len(x)%320 and last:bb=b
 if bb-aa<12800 or bb-aa> b-a or np.sum(e[aa//320:bb//320]>threshold)<5:
    note['reason']='insufficient_core'
 else:
    out['guard']=(aa,bb)
    note.update(left=aa-a,right=b-bb,reason='isolated' if (aa,bb)!=p7 else 'no_isolated')
 return out,note
