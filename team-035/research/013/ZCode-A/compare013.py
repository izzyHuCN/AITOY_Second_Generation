"""013 ZCode-A · paired comparison of the two short runs.

Joins EVAL013_e1_old.csv and EVAL013_e2_new.csv per item and reports, per set:
  - who is right where the other is wrong (win / loss), with ids
  - decision changes
  - per-stratum breakdown for dev40

No new inference; reads the two eval CSVs only.

Writes PAIRED_013.json / PAIRED_013.csv.
"""
import csv
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(tag):
    p = HERE / f"EVAL013_{tag}.csv"
    if not p.exists():
        return {}
    return {r["id"]: r for r in csv.DictReader(p.open(encoding="utf-8-sig"))}


def main():
    a, b = load("e1_old"), load("e2_new")
    if not a or not b:
        print(json.dumps({"state": "waiting for both eval csv"}))
        return
    rows, wins, losses = [], [], []
    for iid in sorted(set(a) & set(b)):
        x, y = a[iid], b[iid]
        ax, ay = int(x["equiv"]), int(y["equiv"])
        rows.append({"id": iid, "set": x["set"], "stratum": x["stratum"],
                     "e1_equiv": ax, "e2_equiv": ay, "e1_top": x["top"], "e2_top": y["top"],
                     "e1_dec": x["decision"], "e2_dec": y["decision"],
                     "e1_margin": x["margin"], "e2_margin": y["margin"]})
        if ay and not ax:
            wins.append(iid)
        if ax and not ay:
            losses.append(iid)
    summary = {"items": len(rows), "e1_equiv": sum(r["e1_equiv"] for r in rows),
               "e2_equiv": sum(r["e2_equiv"] for r in rows),
               "wins_e2": wins, "losses_e2": losses,
               "decision_changes": sum(1 for r in rows if r["e1_dec"] != r["e2_dec"]),
               "decision_crosstab": {f"{k[0]}|{k[1]}": v for k, v in
                                     Counter((r["e1_dec"], r["e2_dec"]) for r in rows).items()},
               "by_set": {}}
    for s in sorted({r["set"] for r in rows}):
        xs = [r for r in rows if r["set"] == s]
        summary["by_set"][s] = {"n": len(xs), "e1": sum(r["e1_equiv"] for r in xs),
                                "e2": sum(r["e2_equiv"] for r in xs),
                                "wins": sum(1 for r in xs if r["e2_equiv"] and not r["e1_equiv"]),
                                "losses": sum(1 for r in xs if r["e1_equiv"] and not r["e2_equiv"])}
    with (HERE / "PAIRED_013.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    (HERE / "PAIRED_013.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
