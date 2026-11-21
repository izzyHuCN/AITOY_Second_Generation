import wave, numpy as np
from pathlib import Path
d=Path(r"C:\AITOY_NEW\Second_Generation\transition-20261120\voice-audition-001")
for name in ["e12nano_1","heartnano_1","e12nano_2","heartnano_2","e12nano_3","heartnano_3"]:
    with wave.open(str(d/(name+".wav")),'rb') as w:
        sr=w.getframerate(); x=np.frombuffer(w.readframes(w.getnframes()),dtype=np.int16).astype(np.float64)/32768
    idx=np.where(np.abs(x)>10**(-45/20))[0]; x=x[idx[0]:idx[-1]+1]
    win=1024; hop=256
    frames=[x[i:i+win] for i in range(0,max(1,len(x)-win+1),hop)]
    frames=[f for f in frames if np.sqrt(np.mean(f*f))>0.01]
    spec=np.abs(np.fft.rfft(np.array(frames)*np.hanning(win),axis=1))
    freqs=np.fft.rfftfreq(win,1/sr)
    centroid=float(np.mean((spec*freqs).sum(1)/np.maximum(spec.sum(1),1e-9)))
    zcr=float(np.mean(np.abs(np.diff(np.signbit(x).astype(int)))))
    print(name,"dur",round(len(x)/sr,3),"centroid",round(centroid,1),"zcr",round(zcr,4),"rms",round(float(np.sqrt(np.mean(x*x))),4))
