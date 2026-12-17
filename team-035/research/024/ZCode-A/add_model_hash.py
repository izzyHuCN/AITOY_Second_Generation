"""Add weight_sha256 / model_file_sha256 columns to EVAL24 CSV rows."""
import csv
import hashlib
import json
from pathlib import Path

H = Path(__file__).resolve().parent
for jp in H.glob("EVAL24_*.json"):
    d = json.loads(jp.read_text(encoding="utf-8"))
    w = d.get("weight_sha256")
    ck = d.get("ckpt")
    fsha = hashlib.sha256(Path(ck).read_bytes()).hexdigest() if ck and Path(ck).exists() else None
    cp = jp.with_suffix(".csv")
    if not cp.exists():
        continue
    with cp.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows or "weight_sha256" in rows[0]:
        continue
    fields = list(rows[0].keys()) + ["weight_sha256", "model_file_sha256"]
    for r in rows:
        r["weight_sha256"] = w
        r["model_file_sha256"] = fsha
    with cp.open("w", encoding="utf-8-sig", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=fields)
        wr.writeheader()
        wr.writerows(rows)
print("updated")
