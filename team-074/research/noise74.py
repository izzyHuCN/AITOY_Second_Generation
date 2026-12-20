"""Host-only microphone input stress test. No saved speech or user model training."""
import numpy as np
def reduce(x,mode):
    # Whole-turn diagnostic prototype. No use of known signal, start time or utterance.
    a=x.astype('f4')/32768
    rms=np.sqrt((a.reshape(-1,320)**2).mean(1))
    bg=np.percentile(rms,15)
    peak=np.percentile(rms,96)
    level=max(bg*2.2,.08*peak,.0025)
    v=rms>level
    mask=np.convolve(v.astype(int),[1,1,1,1,1],mode='same')>=3
    if not mask.any():return np.zeros_like(x)
    pos=np.where(mask)[0]
    y=a
    if bg>.0005 and mode=='reduce':
        win=np.sqrt(np.hanning(513)[:-1])
        f=np.lib.stride_tricks.sliding_window_view(np.pad(a,(256,512)),512)[::256]
        spec=np.fft.rfft(win*f,axis=1)
        energy=(spec.real**2+spec.imag**2)
        n=max(4,len(f)//5)
        # Robust spectrum at the lower-energy end of the turn.
        ix=energy.sum(1).argsort()[:n]
        est=energy[ix].mean(0)
        energy2=np.pad(energy,((1,1),(0,0)),mode='edge')
        smooth=(energy2[:-2]+2*energy+energy2[2:])*.25
        ratio=np.maximum(.035,1-1.55*est/(smooth+1e-10))
        cleaned=np.fft.irfft(spec*ratio)*win
        output=np.zeros(len(a)+1024)
        for i,z in enumerate(cleaned):output[256*i:256*i+512]+=z
        y=output[256:256+len(a)]
    lo=max(0,320*(pos[0]-6));hi=min(len(a),320*(pos[-1]+7))
    r=y[lo:hi]
    # Avoid gain on a transient highest frame. Hard limit serves as a final guard.
    gain=np.clip(.14/max(peak,.005),.5,6)
    o=np.zeros_like(x);o[lo:hi]=np.clip(r*gain*32768,-32400,32400).astype('<i2')
    return o
