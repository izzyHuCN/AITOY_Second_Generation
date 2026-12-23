# -*- coding: utf-8 -*-
"""Re-run 093/H validation (read-only; prints issues).
Usage: python validate.py [input.csv | draft_rows.json]
If no argument: uses 093/H/work/drafts/batch_*.json when present, else ../input.csv.
"""
from pathlib import Path
import json, re, sys, io, csv
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
P = Path(__file__).resolve()
H = P.parents[2] if P.parent.name == "scripts" else P.parents[1]
rows = []
source_label = ""
if len(sys.argv) > 1:
    arg = Path(sys.argv[1])
    if arg.suffix == ".csv":
        rows = list(csv.DictReader(arg.open(encoding="utf-8", newline="")))
        source_label = str(arg)
    else:
        rows = json.loads(arg.read_text("utf-8")); source_label = str(arg)
else:
    d = H / "work" / "drafts"
    files = sorted(d.glob("batch_*.json")) if d.exists() else []
    if files:
        for f in files: rows.extend(json.loads(f.read_text("utf-8")))
        source_label = f"{len(files)} draft batches"
    elif (H / "export" / "input.csv").exists():
        rows = list(csv.DictReader((H / "export" / "input.csv").open(encoding="utf-8", newline="")))
        source_label = "export/input.csv"
    else:
        raise SystemExit("no input found")
issues = []
for r in rows:
    for k in ("id","question","answer","intent","domain","scene","root","keyword"):
        if not r.get(k): issues.append((r.get("id"), "missing", k))
    qn = " ".join(re.findall("[a-z0-9]+", r["question"].lower().replace("'", "").replace("\u2019", "")))
    an = " ".join(re.findall("[a-z0-9]+", r["answer"].lower().replace("'", "").replace("\u2019", "")))
    wq, wa = len(qn.split()), len(an.split())
    if wq < 2: issues.append((r["id"], "q_len_min2_soft", wq))
    if wq > 11: issues.append((r["id"], "q_len", wq))
    if wa > 14: issues.append((r["id"], "a_len", wa))
    if wq > 8: issues.append((r["id"], "q_prefer<=8", wq))
    for col in ("question","answer","root","keyword"):
        if not str(r[col]).isascii(): issues.append((r["id"], "non_ascii", col))
    toks = [t.strip(',?.!;:"') for t in r["question"].lower().split()]
    if r["keyword"].lower() not in toks: issues.append((r["id"], "kw_not_in_q", r["keyword"]))
    if r["domain"] != "简单科普": issues.append((r["id"], "domain", r["domain"]))
for i, r in enumerate(rows):
    exp = "S093" + str(i + 1).zfill(4)
    if r["id"] != exp:
        issues.append((r["id"], "id_order", exp)); break
# duplicate checks (092 similarity duplicate flags are in near_neighbors.csv)
seenq = {}; seena = {}
for r in rows:
    nq = " ".join(re.findall("[a-z0-9]+", r["question"].lower().replace("'", "").replace("\u2019", "")))
    na = " ".join(re.findall("[a-z0-9]+", r["answer"].lower().replace("'", "").replace("\u2019", "")))
    if nq in seenq: issues.append((r["id"], "within_dup_q", seenq[nq]))
    seenq[nq] = r["id"]
    if na in seena: issues.append((r["id"], "within_dup_a", seena[na]))
    seena[na] = r["id"]
hard = [x for x in issues if x[1] != "q_prefer<=8"]
soft = [x for x in issues if x[1] == "q_prefer<=8"]
print("source", source_label, "rows", len(rows), "issues", len(issues), "hard", len(hard), "soft_q_prefer", len(soft))
for x in issues[:200]: print(x)
