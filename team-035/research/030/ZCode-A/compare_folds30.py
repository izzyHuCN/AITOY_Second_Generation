"""030 ZCode-A · compare selected B fold evaluations against frozen 022F A baseline."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]


def read_csv(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def eval_metrics(rows):
    return {"n": len(rows),
            "exact": sum(str(x["exact"]) == "1" for x in rows),
            "equiv": sum(str(x["equiv"]) == "1" for x in rows),
            "top3": sum(str(x["top3"]) == "1" for x in rows),
            "confirm": sum(x["new"] == "confirm" for x in rows),
            "confirm_ok": sum(x["new"] == "confirm" and str(x["equiv"]) == "1" for x in rows),
            "confirm_err": sum(x["new"] == "confirm" and str(x["equiv"]) == "0" for x in rows),
            "missing_top3": sum(int(x["missing_top3"]) for x in rows if x["missing_top3"] != ""),
            "missing_top32": sum(int(x["missing_top32"]) for x in rows if x["missing_top32"] != ""),
            "has_truth": sum(x["missing_top32"] != "" for x in rows)}


def paired(ref, new):
    out = {}
    for metric in ("exact", "equiv", "top3"):
        def ok(x):
            return str(x[metric]) == "1"
        ga = [k for k in new if k in ref and ok(new[k]) and not ok(ref[k])]
        lo = [k for k in new if k in ref and ok(ref[k]) and not ok(new[k])]
        out[metric] = {"gain": len(ga), "loss": len(lo),
                       "gain_ids": [k[1] for k in sorted(ga)],
                       "loss_ids": [k[1] for k in sorted(lo)]}
    def st(x):
        if x["new"] != "confirm":
            return "none"
        return "ok" if str(x["equiv"]) == "1" else ("err" if str(x["equiv"]) == "0" else "na")
    trans = defaultdict(int)
    for k in new:
        if k in ref:
            trans[(st(ref[k]), st(new[k]))] += 1
    out["confirm_transitions"] = {f"{a}->{b}": v for (a, b), v in sorted(trans.items())}
    out["new_confirm_ok"] = trans[("none", "ok")]
    out["lost_confirm_ok"] = trans[("ok", "none")]
    out["new_confirm_err"] = trans[("none", "err")]
    out["removed_confirm_err"] = trans[("err", "none")]
    return out


def frozen_map(sp, seed):
    base = D / "028" / "ZCode-A" / "eval28"
    out = {}
    for sub in ("target", "reg"):
        fn = f"STRESS28_022F_{sp}_{seed}_{sub}.csv"
        for x in read_csv(base / fn):
            k = (x["set"], x["id"], x["pcm_sha256"])
            out[k] = {"set": x["set"],
                      "cand1": x["ref_cand1"], "cand2": x["ref_cand2"], "cand3": x["ref_cand3"],
                      "new": x["ref_new"], "exact": x["ref_exact"], "equiv": x["ref_equiv"],
                      "top3": x["ref_top3"]}
    return out


def key(rows):
    return {(x["set"], x["id"], x["pcm_sha256"]): x for x in rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folds", default="S01_1401,S03_1401,S04_1402")
    ap.add_argument("--arm", default="B")
    args = ap.parse_args()
    out = {"task": "030 ZCode-A", "kind": "compare_folds30", "arm": args.arm, "folds": {}}
    for fold in [f for f in args.folds.split(",") if f]:
        sp, seed = fold.split("_")
        model = f"{args.arm}_{sp}_{seed}"
        rec = {"model": model, "target": None, "regression": None}
        for kn, setname in (("target", sp), ("regression", "regression")):
            p = HERE / f"EVAL30_{model}_{setname}.csv"
            if not p.exists():
                rec[kn] = {"present": False}
                continue
            rows = read_csv(p)
            new = key(rows)
            ref = frozen_map(sp, seed)
            common = [k for k in new if k in ref]
            a_rows = [ref[k] for k in common]
            b_rows = [new[k] for k in common]
            rec[kn] = {"present": True, "n_rows": len(rows), "n_common_frozen": len(common),
                       "A_frozen": eval_metrics([{**x, "missing_top3": "", "missing_top32": ""} for x in a_rows]),
                       "A_frozen_by_set": {
                           s: eval_metrics([{**ref[k], "missing_top3": "", "missing_top32": ""}
                                            for k in common if ref[k]["set"] == s])
                           for s in sorted({ref[k]["set"] for k in common})},
                       "B_selected": eval_metrics(rows),
                       "paired_B_vs_A": paired(ref, new),
                       "B_by_set": {s: eval_metrics([x for x in rows if x["set"] == s])
                                    for s in sorted({x["set"] for x in rows})}}
        out["folds"][fold] = rec
    (HERE / "COMPARE30_FOLDS.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                               encoding="utf-8")
    print(json.dumps({"folds": {f: {k: (v[k] if isinstance(v[k], dict) and v[k].get("present") is False
                                      else "present" if v[k] else None)
                                  for k in ("target", "regression")}
                               for f, v in out["folds"].items()}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
