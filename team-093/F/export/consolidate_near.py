# -*- coding: utf-8 -*-
"""F consolidate_near: merge the 4 near-chunk adjudications, apply F overrides,
and copy evidence files into merged/evidence."""
import csv, io, sys, shutil, collections
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
WS = Path(__file__).resolve().parents[1]
W = WS / "work"
CN = W / "chunks_near"
def load(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))
rows = []
for i in (1, 2, 3, 4):
    p = CN / ("near%02d_decisions.csv" % i)
    part = load(p)
    print(p.name, len(part), dict(collections.Counter(r["disposition"] for r in part)))
    rows += part
raw = {r["id"]: r for r in load(W / "near_raw.csv")}
need = {i for i, r in raw.items() if float(r["h"]) >= 0.72}
assert {r["id"] for r in rows} == need, (len(rows), len(need))
OV = {r["id"]: r for r in load(WS / "export" / "near_overrides.csv")}
out = []
for r in rows:
    n = raw[r["id"]]
    disp, note = r["disposition"], r["reason"]
    if r["id"] in OV:
        disp, note = OV[r["id"]]["disposition"], OV[r["id"]]["note"]
    out.append({"id": r["id"], "near_id": r["near_id"], "disposition": disp, "note": note, "h": n["h"],
                "source": "F改判" if r["id"] in OV else "分块判读"})
with open(WS / "export" / "near_decisions.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["id", "near_id", "disposition", "note", "h", "source"])
    w.writeheader(); w.writerows(out)
print("final counts", dict(collections.Counter(r["disposition"] for r in out)))
print("overrides applied", len(OV))
# conflict re-check after overrides
d = {r["id"]: r for r in out}
mut = [(i, r["near_id"]) for i, r in d.items() if r["disposition"] == "淘汰" and r["near_id"] in d and d[r["near_id"]]["disposition"] == "淘汰"]
print("remaining mutual drops", mut)
chain = [(i, r["near_id"]) for i, r in d.items() if r["disposition"] == "淘汰" and r["near_id"] in d and d[r["near_id"]]["disposition"] == "淘汰" and d[r["near_id"]]["near_id"] != i]
print("remaining drop chains", chain)
E = WS / "merged" / "evidence"
E.mkdir(parents=True, exist_ok=True)
copies = [W / "chunks" / ("chunk%02d_decisions.csv" % i) for i in (1, 2, 3, 4)] + \
         [CN / ("near%02d_decisions.csv" % i) for i in (1, 2, 3, 4)] + \
         [WS / "export" / "format_flags.csv", WS / "export" / "phon_bad.csv", WS / "export" / "format_report.json",
          W / "manual_review.md", W / "near_raw.csv", W / "near_stats.json", W / "step2_probe.json",
          W / "f_near_sample_decisions.csv"]
for p in copies:
    if p.exists():
        shutil.copyfile(p, E / p.name)
print("evidence files", len(list(E.iterdir())))
