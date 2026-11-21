import json,re,wave,shutil
from pathlib import Path
import numpy as np
OCSC=Path(r"C:/AITOY_NEW/Second_Generation/transition-20261120/asr-a-002/data/ocsc")
OUT=Path(__file__).resolve().parent/"field"
SEG=OUT/"segments"; SEG.mkdir(parents=True,exist_ok=True)
PAD=0.05

def clean(t):
    t=re.sub(r"<[^>]*>"," ",t)
    t=re.sub(r"&(uh|um|hm|huh|er|erm|eh|ah)\b"," ",t,flags=re.I)
    t=re.sub(r"\b(xxx|yyy|www)\b"," ",t,flags=re.I)
    t=t.replace("+"," ")
    t=re.sub(r"[^A-Za-z' ]+"," ",t)
    return re.sub(r"\s+"," ",t).strip().lower()

rows=[]
for line in (OCSC/"all_manifest.jsonl").read_text(encoding="utf8").splitlines():
    r=json.loads(line); r["ref"]=clean(r["text"])
    if r["ref"]: rows.append(r)

# cut per file, one read per source wav
by_file={}
for r in rows: by_file.setdefault(r["file"],[]).append(r)
made=0
for f,xs in by_file.items():
    src=OCSC/"wav16"/f"{f}.wav"
    with wave.open(str(src),"rb") as w:
        sr=w.getframerate(); n=w.getnframes(); pcm=np.frombuffer(w.readframes(n),dtype="<i2").copy()
    assert sr==16000, (src,sr)
    for r in xs:
        a=max(0.0,r["start"]-PAD); b=min(len(pcm)/sr,r["end"]+PAD)
        i0=int(a*sr); i1=int(b*sr)
        if i1-i0<400: continue
        name=f"{f}_{int(r['start']*1000):08d}_{int(r['end']*1000):08d}.wav"
        dst=SEG/name
        if not dst.exists():
            with wave.open(str(dst),"wb") as o:
                o.setnchannels(1); o.setsampwidth(2); o.setframerate(sr); o.writeframes(pcm[i0:i1].tobytes())
        r["segment"]=f"segments/{name}"; r["dur"]=round((i1-i0)/sr,3); made+=1

# training manifest: all train rows + 120 pilot test rows (cut into segments too)
train=[r for r in rows if r["split"]=="train" and "segment" in r]
pilot=[json.loads(l) for l in (OCSC/"pilot/manifest.jsonl").read_text(encoding="utf8").splitlines()]
test=[]
for p in pilot:
    # find matching row by file/start/end/text
    matches=[r for r in rows if r["file"]==p["file"] and abs(r["start"]-p["start"])<0.01 and abs(r["end"]-p["end"])<0.01]
    if not matches: continue
    r=matches[0]
    src=OCSC/"wav16"/f"{r['file']}.wav"
    with wave.open(str(src),"rb") as w:
        sr=w.getframerate(); pcm=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").copy()
    a=max(0.0,r["start"]-PAD); b=min(len(pcm)/sr,r["end"]+PAD)
    i0=int(a*sr); i1=int(b*sr)
    name=f"test_{int(r['start']*1000):08d}_{r['file']}.wav"
    dst=SEG/name
    if not dst.exists():
        with wave.open(str(dst),"wb") as o:
            o.setnchannels(1); o.setsampwidth(2); o.setframerate(sr); o.writeframes(pcm[i0:i1].tobytes())
    test.append({"file":f"segments/{name}","ref":r["ref"],"split":"test","age":r["age"],"dur":round((i1-i0)/sr,3)})

with (OUT/"manifest.jsonl").open("w",encoding="utf8") as f:
    for r in train+test:
        f.write(json.dumps({"file":r.get("file") if r.get("split")=="test" else r["segment"],
                            "ref":r["ref"],"split":r["split"],"age":r["age"]},ensure_ascii=False)+"\n")
(OUT/"noise.jsonl").write_text("",encoding="utf8")
(OUT/"test_manifest.jsonl").write_text("\n".join(json.dumps(x,ensure_ascii=False) for x in test)+"\n",encoding="utf8")
stats={"train":len(train),"test":len(test),
       "train_hours":round(sum(r["dur"] for r in train)/3600,2),
       "test_hours":round(sum(r["dur"] for r in test)/3600,2),
       "train_ages":{a:sum(1 for r in train if r["age"]==a) for a in [6,7,8,9]},
       "test_ages":{a:sum(1 for r in test if r["age"]==a) for a in [6,7,8,9]}}
(OUT/"stats.json").write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding="utf8")
print(json.dumps(stats,ensure_ascii=False,indent=2))
