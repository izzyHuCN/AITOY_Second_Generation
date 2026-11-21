
import wave,numpy as np,pathlib
root=pathlib.Path(r"C:\AITOY_NEW\Second_Generation\transition-20261120\voice-audition-001")
def rd(p):
    with wave.open(str(p),'rb') as w:
        return np.frombuffer(w.readframes(w.getnframes()),dtype=np.int16).astype(np.float32)/32768
for i in range(1,4):
    a=rd(root/f"e12nano_{i}.wav"); b=rd(root/f"heartnano_{i}.wav")
    n=min(len(a),len(b)); a=a[:n]; b=b[:n]
    c=float(np.corrcoef(a,b)[0,1]); d=float(np.sqrt(np.mean((a-b)**2)))
    print(i,len(a),'corr',round(c,4),'rmsdiff',round(d,5))
