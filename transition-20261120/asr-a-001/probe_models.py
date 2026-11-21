"""Read-only ASR model A/B over captured WAVs (no runtime files changed)."""
import ctypes as C, hashlib, json, sys, time, wave
from pathlib import Path
import numpy as np

ROOT=Path(r"C:\AITOY_NEW\Second_Generation")
DLL=ROOT/"english/build/babytalk_host.dll"
CLEAN=ROOT/"english/models/citrinet256_int4.mmrt"
NOISY=ROOT/"english/vendor/babytalk-25c9a73b1d54a48b649b781572ac37fdad761d80/models/citrinet256_noisy_int4.mmrt"
OUT=ROOT/"transition-20261120/asr-a-001"

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def transcribe(model, wavs):
    dll=C.CDLL(str(DLL))
    dll.host_open.argtypes=[C.c_char_p]; dll.host_open.restype=C.c_int
    dll.host_asr.argtypes=[C.POINTER(C.c_int16),C.c_int,C.c_char_p,C.c_int,C.POINTER(C.c_double)]
    dll.host_asr.restype=C.c_int
    dll.host_close.argtypes=[]; dll.host_close.restype=None
    rc=dll.host_open(str(model).encode())
    if rc: raise RuntimeError(f"open {model.name} failed {rc}")
    rows=[]
    try:
        for p in wavs:
            with wave.open(str(p),'rb') as w:
                if (w.getnchannels(),w.getsampwidth(),w.getframerate())!=(1,2,16000):raise ValueError(f"bad wav {p}")
                pcm=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').copy()
            out=C.create_string_buffer(1024); t=(C.c_double*3)(); start=time.perf_counter()
            rc=dll.host_asr(pcm.ctypes.data_as(C.POINTER(C.c_int16)),len(pcm),out,len(out),t)
            if rc: raise RuntimeError(f"asr {p} failed {rc}")
            rows.append({"wav":str(p.relative_to(ROOT)),"duration_s":round(len(pcm)/16000,3),
                         "text":out.value.decode("utf8"),"features_ms":round(t[0],2),"model_ms":round(t[1],2),
                         "ctc_ms":round(t[2],2),"wall_ms":round((time.perf_counter()-start)*1000,2)})
    finally:
        dll.host_close()
    return rows

def main():
    labels=json.loads((ROOT/"transition-20261119/software-program/asr-diagnose/report-001/captures.json").read_text(encoding="utf-8"))
    wanted={Path(i["session"])/f'{i["file"]}.wav' for i in labels["items"] if not i["session"].startswith("SELFTEST_")}
    wavs=sorted(p for p in (ROOT/"english/output/asr-captures").glob("*/*.wav") if p.relative_to(ROOT/"english/output/asr-captures") in wanted)
    assert len(wavs)==25, len(wavs)
    result={"clean":{"model":str(CLEAN.relative_to(ROOT)),"sha256":sha(CLEAN),"rows":transcribe(CLEAN,wavs)},
            "noisy":{"model":str(NOISY.relative_to(ROOT)),"sha256":sha(NOISY),"rows":transcribe(NOISY,wavs)}}
    (OUT/"model_ab.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    for a,b in zip(result["clean"]["rows"],result["noisy"]["rows"]):
        print(f'{a["wav"].split("/")[-1]:<42} clean={a["text"]!r:<32} noisy={b["text"]!r}')

if __name__=="__main__":main()
