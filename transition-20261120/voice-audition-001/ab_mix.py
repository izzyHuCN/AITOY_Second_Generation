
import wave,numpy as np,pathlib
out=pathlib.Path(r"C:\AITOY_NEW\Second_Generation\transition-20261120\voice-audition-001")
def rd(p):
    with wave.open(str(p),'rb') as w:
        return np.frombuffer(w.readframes(w.getnframes()),dtype=np.int16).copy(),w.getframerate()
def wr(p,chunks,sr):
    a=np.concatenate(chunks)
    with wave.open(str(p),'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(a.tobytes())
    print(p.name,round(len(a)/sr,2),'s')
for i,name in enumerate(["hello","story","command"],1):
    a,sr=rd(out/f"e12nano_{i}.wav"); b,_=rd(out/f"heartnano_{i}.wav")
    gap=np.zeros(int(sr*0.7),dtype=np.int16)
    wr(out/f"AB_{i}_{name}.wav",[a,gap,b],sr)
# all six in order, 0.5s gaps
chunks=[]
for i in range(1,4):
    for v in ["e12nano","heartnano"]:
        a,sr=rd(out/f"{v}_{i}.wav"); chunks += [a,np.zeros(int(sr*0.5),dtype=np.int16)]
wr(out/"AB_ALL_e12_then_heart.wav",chunks,sr)
