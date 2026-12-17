"""031 ZCode-A · main BAL vs frozen 022F A comparison + separate P135 ablation."""
import csv
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
FOLDS = [("S01", "1401"), ("S02", "1401"), ("S03", "1401"), ("S04", "1401")]


def read_csv(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def eval_metrics(rows, has_missing=True):
    eq = lambda v: str(v) == "1"
    out = {"n": len(rows), "exact": sum(eq(x["exact"]) for x in rows),
           "equiv": sum(eq(x["equiv"]) for x in rows), "top3": sum(eq(x["top3"]) for x in rows),
           "confirm": sum(x["new"] == "confirm" for x in rows),
           "confirm_ok": sum(x["new"] == "confirm" and eq(x["equiv"]) for x in rows),
           "confirm_err": sum(x["new"] == "confirm" and str(x["equiv"]) == "0" for x in rows)}
    if has_missing:
        out["missing_top3"] = sum(int(x["missing_top3"]) for x in rows if x.get("missing_top3", "") != "")
        out["missing_top32"] = sum(int(x["missing_top32"]) for x in rows if x.get("missing_top32", "") != "")
        out["has_truth"] = sum(x.get("missing_top32", "") != "" for x in rows)
    return out


def paired(ref, new):
    out = {}
    for m in ("exact", "equiv", "top3"):
        ok = lambda x: str(x[m]) == "1"
        ga = [k for k in new if k in ref and ok(new[k]) and not ok(ref[k])]
        lo = [k for k in new if k in ref and ok(ref[k]) and not ok(new[k])]
        out[m] = {"gain": len(ga), "loss": len(lo),
                  "gain_ids": [k[1] for k in sorted(ga)], "loss_ids": [k[1] for k in sorted(lo)]}
    def st(x):
        if x["new"] != "confirm":
            return "none"
        return "ok" if str(x["equiv"]) == "1" else ("err" if str(x["equiv"]) == "0" else "na")
    tr = defaultdict(int)
    for k in new:
        if k in ref:
            tr[(st(ref[k]), st(new[k]))] += 1
    out["confirm_transitions"] = {f"{a}->{b}": v for (a, b), v in sorted(tr.items())}
    out["new_confirm_ok"] = tr[("none", "ok")]
    out["lost_confirm_ok"] = tr[("ok", "none")]
    out["new_confirm_err"] = tr.get(("none", "err"), 0)
    out["removed_confirm_err"] = tr.get(("err", "none"), 0)
    return out


def frozen_map(sp, seed):
    base = D / "028" / "ZCode-A" / "eval28"
    out = {}
    for sub in ("target", "reg"):
        for x in read_csv(base / f"STRESS28_022F_{sp}_{seed}_{sub}.csv"):
            out[(x["set"], x["id"], x["pcm_sha256"])] = {
                "set": x["set"], "cand1": x["ref_cand1"], "cand2": x["ref_cand2"], "cand3": x["ref_cand3"],
                "new": x["ref_new"], "exact": x["ref_exact"], "equiv": x["ref_equiv"], "top3": x["ref_top3"]}
    return out


def key(rows):
    return {(x["set"], x["id"], x["pcm_sha256"]): x for x in rows}


def compare_model(tag, sp, seed, arm_original=True):
    out = {"model": tag, "speaker": sp, "seed": seed}
    ref = frozen_map(sp, seed) if arm_original else None
    for kn, setname in (("target", sp), ("regression", "regression")):
        p = HERE / f"EVAL31_{tag}_{setname}.csv"
        if not p.exists():
            out[kn] = {"present": False}
            continue
        rows = read_csv(p)
        new = key(rows)
        rec = {"present": True, "n": len(rows), "selected": eval_metrics(rows),
               "by_set": {s: eval_metrics([x for x in rows if x["set"] == s])
                          for s in sorted({x["set"] for x in rows})}}
        if ref is not None:
            common = [k for k in new if k in ref]
            rec["n_common_frozen"] = len(common)
            rec["A_frozen"] = eval_metrics([{**ref[k], "missing_top3": "", "missing_top32": ""} for k in common], False)
            rec["A_frozen_by_set"] = {
                s: eval_metrics([{**ref[k], "missing_top3": "", "missing_top32": ""}
                                 for k in common if ref[k]["set"] == s], False)
                for s in sorted({ref[k]["set"] for k in common})}
            rec["paired_vs_A"] = paired(ref, new)
        out[kn] = rec
    return out


def main():
    main_out = {"task": "031 ZCode-A", "kind": "compare31_main", "arm": "BAL", "folds": {}}
    for sp, seed in FOLDS:
        tag = f"BAL_{sp}_{seed}"
        main_out["folds"][f"{sp}_{seed}"] = compare_model(tag, sp, seed, arm_original=True)
    # aggregate totals over four target 200
    totA = totB = ga = lo = 0
    for fold, v in main_out["folds"].items():
        t = v["target"]
        if t.get("present") and "A_frozen" in t:
            totA += t["A_frozen"]["equiv"]; totB += t["selected"]["equiv"]
            ga += t["paired_vs_A"]["equiv"]["gain"]; lo += t["paired_vs_A"]["equiv"]["loss"]
    main_out["totals_target4fold"] = {"A_equiv": totA, "BAL_equiv": totB, "net": totB - totA,
                                      "gain": ga, "loss": lo}
    (HERE / "COMPARE31_MAIN.json").write_text(json.dumps(main_out, ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf-8")
    # ablation separate
    ab = {"task": "031 ZCode-A", "kind": "compare31_ablation",
          "note": "Q/pilot135 ablation is separate; not part of main BAL vs A comparison",
          "P135_S02_1401_vs_frozen_A": compare_model("P135_S02_1401", "S02", "1401", arm_original=True)}
    # vs BAL on S02_1401
    balp = HERE / "EVAL31_BAL_S02_1401_S02.csv"
    p135p = HERE / "EVAL31_P135_S02_1401_S02.csv"
    if balp.exists() and p135p.exists():
        b = key(read_csv(balp)); p = key(read_csv(p135p))
        ab["P135_S02_1401_vs_BAL_S02_1401"] = {
            "n_common": len(set(b) & set(p)),
            "BAL_S02": eval_metrics(list(b.values())),
            "P135_S02": eval_metrics(list(p.values())),
            "paired_vs_BAL": paired(b, p)}
    for kn, setname in (("target", "S02"), ("regression", "regression")):
        p = HERE / f"EVAL31_P135_S02_1401_{setname}.csv"
        if p.exists():
            rows = read_csv(p)
            ab[f"P135_S02_1401_{kn}"] = {"n": len(rows), "selected": eval_metrics(rows),
                                         "by_set": {s: eval_metrics([x for x in rows if x["set"] == s])
                                                    for s in sorted({x["set"] for x in rows})}}
    (HERE / "COMPARE31_ABLATION.json").write_text(json.dumps(ab, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"totals": main_out["totals_target4fold"],
                      "main_folds": {f: {"target": v["target"].get("selected") if v["target"].get("present") else None,
                                         "A": v["target"].get("A_frozen") if v["target"].get("present") else None,
                                         "paired": {k: (v["target"]["paired_vs_A"][k]["gain"], v["target"]["paired_vs_A"][k]["loss"])
                                                    for k in ("exact", "equiv", "top3")}
                                                    if v["target"].get("present") else None}
                                      for f, v in main_out["folds"].items()},
                      "ablation_present": "P135_S02_1401_target" in ab}, ensure_ascii=False))


if __name__ == "__main__":
    main()
