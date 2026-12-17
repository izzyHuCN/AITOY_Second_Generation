"""Fix EVAL34 paired/single diagnostics to key rows by (fold, group, id, pcm)
so duplicate oos50 ids with distinct audio do not collide; recompute from EVAL34_ROWS.csv."""
import csv
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
FOLDS = ("S01", "S02", "S03", "S04")


def main():
    rows = []
    for r in csv.DictReader(open(HERE / "EVAL34_ROWS.csv", encoding="utf-8-sig")):
        r["step"] = int(r["step"])
        rows.append(r)
    jp = HERE / "EVAL34.json"
    ev = json.loads(jp.read_text(encoding="utf-8"))

    def trans(sub, a, b):
        def key(x, ms):
            return x["model"] == ms[0] and int(x["step"]) == int(ms[1])
        amap = {(x["fold"], x["group"], x["id"], x["pcm"]): x for x in sub if key(x, a)}
        bmap = {(x["fold"], x["group"], x["id"], x["pcm"]): x for x in sub if key(x, b)}
        if set(amap) != set(bmap):
            raise SystemExit(f"paired keys mismatch {a} {b} {len(amap)} {len(bmap)}")
        eq = lambda x: int(str(x["equiv"]) == "1")
        ks = list(amap)
        return {"n": len(ks),
                "equiv_a": sum(eq(amap[k]) for k in ks), "equiv_b": sum(eq(bmap[k]) for k in ks),
                "equiv_gain": sum(eq(bmap[k]) and not eq(amap[k]) for k in ks),
                "equiv_loss": sum(eq(amap[k]) and not eq(bmap[k]) for k in ks),
                "exact_a": sum(int(str(amap[k]["exact"]) == "1") for k in ks),
                "exact_b": sum(int(str(bmap[k]["exact"]) == "1") for k in ks),
                "confirm_ok_a": sum(amap[k]["new"] == "confirm" and eq(amap[k]) for k in ks),
                "confirm_ok_b": sum(bmap[k]["new"] == "confirm" and eq(bmap[k]) for k in ks),
                "confirm_err_q_a": sum(amap[k]["new"] == "confirm" and not eq(amap[k]) for k in ks),
                "confirm_err_q_b": sum(bmap[k]["new"] == "confirm" and not eq(bmap[k]) for k in ks)}
    pairs = [(("C032", 400), ("F5000_raw", 0)), (("F5000_raw", 0), ("F5adapt", 400)),
             (("C032", 400), ("F5adapt", 400))]
    out_p = {}
    for a, b in pairs:
        nm = f"{a[0]}_s{a[1]}__to__{b[0]}_s{b[1]}"
        t = {"all_target": trans([x for x in rows if x["group"] == x["fold"]], a, b),
             "regression_all": trans([x for x in rows if x["group"] != x["fold"]], a, b),
             "by_fold_target": {sp: trans([x for x in rows if x["fold"] == sp and x["group"] == sp], a, b)
                                for sp in FOLDS}}
        for s in ("user_orig", "user_para", "oos50", "public100"):
            t[s] = trans([x for x in rows if x["group"] == s], a, b)
        out_p[nm] = t
    for st in (50, 100, 200, 400):
        a, b = ("F5000_raw", 0), ("F5adapt", st)
        t = {"all_target": trans([x for x in rows if x["group"] == x["fold"]], a, b),
             "regression_all": trans([x for x in rows if x["group"] != x["fold"]], a, b),
             "by_fold_target": {sp: trans([x for x in rows if x["fold"] == sp and x["group"] == sp], a, b)
                                for sp in FOLDS}}
        for s in ("user_orig", "user_para", "oos50", "public100"):
            t[s] = trans([x for x in rows if x["group"] == s], a, b)
        out_p[f"F5000_raw_s0__to__F5adapt_s{st}"] = t
    ev["paired"] = out_p
    # single vs per-fold diagnostic keyed by (group,id,pcm)
    def reg_items(model, step):
        per = defaultdict(dict)
        for x in rows:
            if x["model"] == model and int(x["step"]) == int(step) and x["group"] != x["fold"]:
                per[(x["group"], x["id"], x["pcm"])][x["fold"]] = x["cand1"]
        return per
    raw = reg_items("F5000_raw", 0)
    raw_dis = sum(1 for k, v in raw.items() if len(set(v.values())) > 1)
    out_s = {
        "F5000_raw": {"single_weight": True, "weight_sha256":
                      "99ba58f9f2cef8fa0492ac05acec24506a0df19046ad02afd045a905c763e630",
                      "shared_regression_items": len(raw), "top1_folds_disagree": raw_dis,
                      "note": "one public weight applied to all four folds; predictions identical on shared inputs"},
        "per_fold_models": {},
        "note": "C032 and F5adapt are four different leave-one-speaker-out weights, not one publishable weight",
    }
    for mname, step in (("C032", 400), ("F5adapt", 400)):
        per = reg_items(mname, step)
        dis = sum(1 for k, v in per.items() if len(set(v.values())) > 1)
        out_s["per_fold_models"][f"{mname}_s{step}"] = {
            "shared_regression_items": len(per), "top1_folds_disagree": dis}
    ev["single_vs_perfold_weights"] = out_s
    ev["paired_key_includes_pcm"] = True
    ev["paired_recomputed_from_rows"] = True
    jp.write_text(json.dumps(ev, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"paired_n": {k: {"target": v["all_target"]["n"], "reg": v["regression_all"]["n"],
                                      "oos50": v["oos50"]["n"], "public100": v["public100"]["n"]}
                                  for k, v in out_p.items() if k in
                                  ("C032_s400__to__F5000_raw_s0", "F5000_raw_s0__to__F5adapt_s400",
                                   "C032_s400__to__F5adapt_s400")},
                      "paired400": {k: {q: out_p[k]["all_target"][q] for q in
                                        ("equiv_a", "equiv_b", "equiv_gain", "equiv_loss")}
                                    for k in ("C032_s400__to__F5000_raw_s0", "F5000_raw_s0__to__F5adapt_s400",
                                              "C032_s400__to__F5adapt_s400")},
                      "single": out_s}, ensure_ascii=False))


if __name__ == "__main__":
    main()
