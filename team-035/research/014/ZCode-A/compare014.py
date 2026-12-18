"""014 ZCode-A · per-set, per-item comparison of the paired arms.

Reads EVAL4_<tag>.csv (per-item verdicts) and reports, per set:
  - exact / equivalent / top-3 counts with their own denominators
  - treat vs control wins and losses (ids), and treat vs X1
  - wrong confirmations (decision=confirm and not equivalent) and accepts
It never merges sets into one percentage.

Writes COMPARE014.json and COMPARE014_WINS.csv.
"""
import csv
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE / "trainpkg_v4"


def load(tag):
    p = PKG / f"EVAL4_{tag}.csv"
    if not p.exists():
        return {}
    return {(r["set"], r["id"]): r for r in csv.DictReader(p.open(encoding="utf-8-sig"))}


def blk(d, s):
    xs = [v for (k, _i), v in d.items() if k == s]
    if not xs:
        return None
    return {"n": len(xs), "exact": sum(int(x["exact"]) for x in xs),
            "equiv": sum(int(x["equiv"]) for x in xs), "top3": sum(int(x["top3"]) for x in xs),
            "wrong_confirm": sum(1 for x in xs if x["decision"] == "confirm" and not int(x["equiv"])),
            "accept": sum(1 for x in xs if x["decision"] == "accept")}


def main():
    tags = ["x1", "c1401", "t1401", "c1402", "t1402"]
    D = {t: load(t) for t in tags}
    sets = sorted({k[0] for k in D["t1401"]}) if D["t1401"] else []
    out = {"sets": {}, "wins": []}
    for s in sets:
        row = {t: blk(D[t], s) for t in tags if D[t]}
        out["sets"][s] = row
        for t, base in (("t1401", "c1401"), ("t1401", "x1"), ("t1402", "c1402"), ("t1402", "x1")):
            if not D[t] or not D[base]:
                continue
            ids = [i for (k, i) in D[t] if k == s and (k, i) in D[base]]
            wins = [i for i in ids if int(D[t][(s, i)]["equiv"]) and not int(D[base][(s, i)]["equiv"])]
            loss = [i for i in ids if int(D[base][(s, i)]["equiv"]) and not int(D[t][(s, i)]["equiv"])]
            out["wins"].append({"set": s, "versus": base, "arm": t, "wins": wins, "losses": loss,
                                "net": len(wins) - len(loss)})
    (HERE / "COMPARE014.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (HERE / "COMPARE014_WINS.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["set", "arm", "versus", "wins", "losses", "net"])
        for r in out["wins"]:
            w.writerow([r["set"], r["arm"], r["versus"], ",".join(r["wins"]), ",".join(r["losses"]), r["net"]])
    print(json.dumps({"sets": list(out["sets"]), "wins": out["wins"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
