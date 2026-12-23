# -*- coding: utf-8 -*-
"""F near-neighbour check with the local frozen MiniLM teacher (052/control/minilm.py).
Compares every new 093 row (G+H, with F answer fixes applied) against the pool
092 combined + new rows, on question / answer / joint, h = max(q, a-0.055, j).
Read-only on 092/090/G/H; writes only under 093/F.
Usage: python -B near_check.py
"""
import csv, io, sys, re, json, hashlib, math
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
import torch
from torch.nn import functional as F
from functools import lru_cache
WS = Path(__file__).resolve().parents[1]
D0 = WS.parents[1]
O = D0 / "052" / "control"
def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
src = (O / "minilm.py").read_text("utf8")
exec(src[src.index("from functools"):src.index("if __name__")])
WORD = re.compile(r"[a-z0-9]+")
def load(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))
FIX = json.loads((WS / "export" / "answer_fixes.json").read_text("utf8"))
old = load(D0 / "092" / "content" / "combined.csv")
new = []
for tag, p in (("G", D0 / "093" / "G" / "export" / "input.csv"), ("H", D0 / "093" / "H" / "export" / "input.csv")):
    for r in load(p):
        r = dict(r); r["src"] = tag
        if r["id"] in FIX: r["answer"] = FIX[r["id"]]
        new.append(r)
pool = [dict(r, src="092") for r in old] + new
texts = [t for r in pool for t in (r["question"], r["answer"], r["question"] + " " + r["answer"])]
cache_path = WS / "work" / "emb_f.pt"
e = {}
for p in (D0 / "090" / "content" / "emb.pt", D0 / "092" / "content" / "cache.pt"):
    e.update(torch.load(p, map_location="cpu", weights_only=True))
missing = list(dict.fromkeys(t for t in texts if t not in e))
print("pool", len(pool), "new", len(new), "texts", len(texts), "missing", len(missing), flush=True)
if missing:
    teacher = Teacher()
    vecs = teacher.encode(missing)
    for t, v in zip(missing, vecs):
        e[t] = v
    torch.save({t: e[t] for t in missing}, cache_path)
X = torch.stack([e[t] for t in texts]).view(len(pool), 3, -1)
Xn = X[len(old):]
q = Xn[:, 0] @ X[:, 0].T
a = Xn[:, 1] @ X[:, 1].T
j = Xn[:, 2] @ X[:, 2].T
h = torch.maximum(q, torch.maximum(a - 0.055, j))
for i in range(len(new)):
    h[i, len(old) + i] = -9
out = []
for i, r in enumerate(new):
    hi = int(h[i].argmax())
    qi = int(q[i].argmax()); ai = int(a[i].argmax()); ji = int(j[i].argmax())
    dim = "q" if hi == qi else ("a" if hi == ai else "j")
    n = pool[hi]
    out.append(dict(id=r["id"], src=r["src"], near_id=n["id"], near_src=n["src"], h=round(float(h[i, hi]), 4),
                    q_sim=round(float(q[i, hi]), 4), a_sim=round(float(a[i, hi]), 4), j_sim=round(float(j[i, hi]), 4),
                    dim=dim, near_q=n["question"], near_a=n["answer"],
                    q_max=round(float(q[i, qi]), 4), q_max_id=pool[qi]["id"],
                    a_max=round(float(a[i, ai]), 4), a_max_id=pool[ai]["id"],
                    j_max=round(float(j[i, ji]), 4), j_max_id=pool[ji]["id"]))
with open(WS / "work" / "near_raw.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
    w.writeheader(); w.writerows(out)
def norm(t):
    return " ".join(WORD.findall(t.lower().replace(chr(8217), "").replace(chr(39), "")))
nq = {}; na = {}
for r in pool:
    nq.setdefault(norm(r["question"]), []).append(r["id"])
    na.setdefault(norm(r["answer"]), []).append(r["id"])
dup = []
for r in new:
    for tag, d in (("q", nq), ("a", na)):
        k = norm(r["question"] if tag == "q" else r["answer"])
        if len(d[k]) > 1: dup.append((r["id"], tag, d[k]))
stats = {"pool": len(pool), "new": len(new), "missing_encoded": len(missing), "dups": dup,
         "h>=0.72": sum(1 for o in out if o["h"] >= 0.72),
         "h>=0.70": sum(1 for o in out if o["h"] >= 0.70),
         "h>=0.64": sum(1 for o in out if o["h"] >= 0.64),
         "near_is_new": sum(1 for o in out if o["near_src"] != "092")}
json.dump(stats, open(WS / "work" / "near_stats.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(stats, ensure_ascii=False, indent=1), flush=True)
