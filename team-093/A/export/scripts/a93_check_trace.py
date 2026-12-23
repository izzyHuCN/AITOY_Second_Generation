"""093-A self check: the per-chunk trace must be non-negative and monotonic.
Reads work/build/trace.csv, writes work/build/trace_check.json."""
import csv, json
from pathlib import Path

A = Path(__file__).resolve().parents[2]
BUILD = A / "work/build"
DUR = ["wait_us", "xfer_us", "front_us", "enc_us", "dec_us", "sync_us"]
ORDER = ["ready_us", "submit_us", "done_us", "avail_us"]

rows = list(csv.DictReader((BUILD / "trace.csv").open(encoding="utf-8-sig", newline="")))
bad = []
for r in rows:
    v = {k: int(r[k]) for k in r if k.endswith("_us") or k in ("index", "rows", "kind", "reason", "sample", "early")}
    for k in DUR:
        if v[k] < 0:
            bad.append((r["sample"], r["early"], r["index"], k, v[k]))
    seq = [v[k] for k in ORDER if v[k]]
    if seq != sorted(seq):
        bad.append((r["sample"], r["early"], r["index"], "order", seq))
    if v["enc_us"] < v["dec_us"] or v["enc_us"] < v["sync_us"]:
        bad.append((r["sample"], r["early"], r["index"], "dec/sync outside enc", [v["enc_us"], v["dec_us"], v["sync_us"]]))

by = {}
for r in rows:
    key = (int(r["sample"]), int(r["early"]))
    by.setdefault(key, []).append(int(r["done_us"]))
for key, seq in by.items():
    if seq != sorted(seq):
        bad.append((key[0], key[1], "-", "done_us not monotonic", seq))

summary = dict(rows=len(rows), samples=sorted({int(r["sample"]) for r in rows}),
               early_modes=sorted({int(r["early"]) for r in rows}),
               chunks=sorted({int(r["index"]) for r in rows}),
               negative_or_unordered=len(bad), problems=bad[:20],
               fields=DUR + ORDER + ["index", "rows", "span_a", "span_b", "kind", "reason"])
(BUILD / "trace_check.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf8")
print(json.dumps(summary, ensure_ascii=False)[:900])
assert not bad, bad[:5]
print("PASS trace self check")
