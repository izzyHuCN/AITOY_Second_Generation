"""030 ZCode-A · lock scheme using internal dev98 only (per SELECTION_RULE_030.json)."""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read_csv(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def metrics(rows):
    return {"n": len(rows),
            "exact": sum(str(x["exact"]) == "1" for x in rows),
            "equiv": sum(str(x["equiv"]) == "1" for x in rows),
            "top3": sum(str(x["top3"]) == "1" for x in rows),
            "confirm": sum(x["new"] == "confirm" for x in rows),
            "confirm_ok": sum(x["new"] == "confirm" and str(x["equiv"]) == "1" for x in rows),
            "confirm_err": sum(x["new"] == "confirm" and str(x["equiv"]) == "0" for x in rows),
            "missing_top3": sum(int(x["missing_top3"]) for x in rows if x["missing_top3"] != ""),
            "missing_top32": sum(int(x["missing_top32"]) for x in rows if x["missing_top32"] != "")}


def keyrows(rows):
    return {(x["set"], x["id"], x["pcm_sha256"]): x for x in rows}


def paired(a, b):
    out = {}
    for m in ("exact", "equiv", "top3"):
        ga = [k for k in b if k in a and str(b[k][m]) == "1" and str(a[k][m]) != "1"]
        lo = [k for k in b if k in a and str(a[k][m]) == "1" and str(b[k][m]) != "1"]
        out[m] = {"gain": len(ga), "loss": len(lo),
                  "gain_ids": [k[1] for k in sorted(ga)], "loss_ids": [k[1] for k in sorted(lo)]}
    for val in ("ok", "err"):
        def st(x):
            if x["new"] != "confirm":
                return "none"
            return "ok" if str(x["equiv"]) == "1" else ("err" if str(x["equiv"]) == "0" else "na")
        out[f"new_confirm_{val}"] = sum(1 for k in b if k in a and st(b[k]) == val and st(a[k]) != val)
        out[f"lost_confirm_{val}"] = sum(1 for k in b if k in a and st(a[k]) == val and st(b[k]) != val)
    out["row_candidate_diff"] = sum(1 for k in b if k in a and (b[k]["cand1"], b[k]["new"]) != (a[k]["cand1"], a[k]["new"]))
    return out


def main():
    arms = {}
    rows = {}
    for arm in ("A", "B", "C"):
        rid = f"{arm}_S02_1401"
        p = HERE / f"EVAL30_{rid}_dev98.csv"
        if not p.exists():
            raise SystemExit(f"missing {p}")
        rows[arm] = keyrows(read_csv(p))
        arms[arm] = metrics(list(rows[arm].values()))
    order = {"A": 0, "B": 1, "C": 2}
    def score(arm):
        m = arms[arm]
        return (m["equiv"], m["exact"], -m["confirm_err"], m["top3"], -order[arm])
    selected = max(("A", "B", "C"), key=score)
    out = {"task": "030 ZCode-A", "kind": "selection_lock",
           "rule_file": "SELECTION_RULE_030.json",
           "internal_dev": "dev98 (98 user dev recordings; never in training folds)",
           "metrics": arms,
           "paired_vs_A": {arm: paired(rows["A"], rows[arm]) for arm in ("B", "C")},
           "selected": selected,
           "locked": True,
           "note": "four-person sets and Q error map were not used for selection",
           "screen_evidence": "dev98 metrics computed with full 1000-sentence chosen CTC; no tuning on four-person sets"}
    (HERE / "SELECTION_030.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"metrics": arms, "paired": out["paired_vs_A"], "selected": selected}, ensure_ascii=False))


if __name__ == "__main__":
    main()
