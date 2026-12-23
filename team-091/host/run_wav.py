"""Portable Windows x64 091 OV2 inference adapter; no microphone or network on inference."""
import argparse, ctypes as C, hashlib, json, wave
from pathlib import Path

EXPECTED = {
    "oido_v2a.tnm": (7705504, "401db1f5e7789cef76c2953c108778539eb668aef9524e82bff7ea3e265c07ef"),
    "oido_v2.tlm": (1288852, "8329a4c94992653f6d1592be1d7747f2d3009473767d0d25c81c17a72af91283"),
    "tokenizer.model": (260411, "d9b04033136c5d0413047fe94d2f0ab6cb088d292014bb076ee1700bdac545a9"),
}
def checked(folder, name):
    b = (Path(folder)/name).read_bytes()
    n, sha = EXPECTED[name]
    if len(b) != n or hashlib.sha256(b).hexdigest() != sha:
        raise ValueError("Model hash mismatch: " + name)
    return b

class Item(C.Structure):
    _fields_=[("i",C.c_int),("v",C.c_float)]
class Out(C.Structure):
    _fields_=[("lm",C.c_char*4096),("raw",C.c_char*4096),("nf",C.c_int),("k",C.c_int),("best",Item*3),("t",C.c_int64),("r",C.c_int64)]

class OV2A:
    """One instance per process; native host wrapper is not thread-safe."""
    def __init__(self, model_dir, dll_dir):
        self.lib=C.CDLL(str(Path(dll_dir).resolve()/"host83.dll"))
        self.front=C.CDLL(str(Path(dll_dir).resolve()/"front90.dll"))
        def pad(b): return b.ljust((len(b)+4095)//4096*4096,b"\xff")
        self.x=pad(checked(model_dir,"oido_v2a.tnm"))
        self.y=pad(checked(model_dir,"oido_v2.tlm"))
        checked(model_dir,"tokenizer.model")
        self.lib.host84.argtypes=[C.c_char_p]*3+[C.c_int,C.POINTER(Out)]+5*[C.c_int]
        self.lib.sequence91.argtypes=[C.POINTER(C.c_int),C.c_int]
        self.lib.inspect91.argtypes=[C.POINTER(C.c_int)]
        self.lib.step88.argtypes=[C.c_int]
        self.lib.finish84.argtypes=[]
        self.lib.finish84.restype=None
        self.front.sequenceFront91.argtypes=[C.c_char_p,C.c_int,C.c_int,C.POINTER(C.c_int),C.POINTER(C.c_int)]
    def infer_pcm(self, pcm):
        """16 kHz mono PCM16 LE; up to 5.6 seconds; returns text and ranked acoustic slots."""
        if not 800 <= len(pcm) <= 179200 or len(pcm)%2: raise ValueError("PCM needs 400..89600 samples")
        buf=(bytes(12800)+pcm).ljust(192000,b"\0")
        ev=(C.c_int*906)(); diag=(C.c_int*3)()
        count=self.front.sequenceFront91(buf,96000,1,ev,diag)
        if not 0<count<=301: return {"status":"no_supported_capture","ctc":"","lm":"","ids":[],"scores":[]}
        out=Out()
        if self.lib.sequence91(ev,count): raise RuntimeError("sequence rejected")
        self.lib.step88(320)
        rc=self.lib.host84(self.x,self.y,buf,len(buf)//2,C.byref(out),2,0,0,0,0)
        if rc: raise RuntimeError("native inference failed: "+str(rc))
        q=(C.c_int*9)(); self.lib.inspect91(q)
        return {"status":"ok","ctc":out.raw.decode(),"lm":out.lm.decode(),"frames":out.nf,"ids":list(q[:6:2]),"scores":list(q[1:6:2]),"bank":"team-091/replay.csv","restart_count":diag[2]}
    def close(self): self.lib.finish84()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("wav",type=Path); p.add_argument("--model-dir",type=Path,default=Path(__file__).parent/"models")
    p.add_argument("--dll-dir",type=Path,default=Path(__file__).parent)
    a=p.parse_args()
    with wave.open(str(a.wav),"rb") as w:
        if (w.getframerate(),w.getnchannels(),w.getsampwidth(),w.getcomptype())!=(16000,1,2,"NONE"): raise ValueError("Expected mono 16 kHz PCM16 WAV")
        pcm=w.readframes(w.getnframes())
    m=OV2A(a.model_dir,a.dll_dir)
    try: print(json.dumps(m.infer_pcm(pcm),ensure_ascii=False))
    finally: m.close()

if __name__=="__main__": main()
