import csv, re, sys
from pathlib import Path
D0=Path(r"C:/AITOY_NEW/Second_Generation/transition-20261208/en-asr-target/specialized-asr/core-rebuild/真人定向采集")
def rd(p):
    with Path(p).open(encoding="utf-8-sig", newline="") as h: return list(csv.DictReader(h))
def norm(q):
    return " ".join(re.sub("[^a-z']+"," ",q.lower().replace("’","'")).split())
a=rd(D0/"092/voice/index.csv")
print("092 rows", len(a))
for p in ["090/voice/index.csv","091/voice/index.csv"]:
    f=D0/p
    print(p, f.exists())
    if f.exists():
        b=rd(f)
        print("  rows", len(b), "cols", list(b[0].keys())[:8])
        na=[norm(r["question"]) for r in b]
        nb=[norm(r["question"]) for r in a[:len(b)]]
        print("  same order prefix:", na==nb)
        print("  same set:", set(na)==set(nb[:len(na)]))
        if na!=nb:
            i=next(k for k,(x,y) in enumerate(zip(na,nb)) if x!=y)
            print("  first diff at", i, repr(na[i]), "|", repr(nb[i]))
            print("  ids", b[i].get("id"), a[i].get("id"))
        if "slot" in b[0]: print("  slot col ok")