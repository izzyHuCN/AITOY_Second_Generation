"""030 ZCode-A · summarize selection A/B/C, reproduce frozen baseline, paired gains/losses."""
import csv
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]


def read_csv(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def load_eval(model, setname):
    p = HERE / f"EVAL30_{model}_{setname}.csv"
    if not p.exists():
        return None
    return read_csv(p)


def eval_metrics(rows):
    return {
        "n": len(rows),
        "exact": sum(str(x["exact"]) == "1" for x in rows),
        "equiv": sum(str(x["equiv"]) == "1" for x in rows),
        "top3": sum(str(x["top3"]) == "1" for x in rows),
        "confirm": sum(x["new"] == "confirm" for x in rows),
        "confirm_ok": sum(x["new"] == "confirm" and str(x["equiv"]) == "1" for x in rows),
        "confirm_err": sum(x["new"] == "confirm" and str(x["equiv"]) == "0" for x in rows),
        "missing_top3": sum(int(x["missing_top3"]) for x in rows if x["missing_top3"] != ""),
        "missing_top32": sum(int(x["missing_top32"]) for x in rows if x["missing_top32"] != ""),
        "has_truth": sum(x["missing_top32"] != "" for x in rows),
    }


def paired_vs(refrows, newrows):
    """refrows/newrows keyed by (set,id,pcm); returns counts + gains/losses by key."""
    out = {}
    for metric in ("exact", "equiv", "top3"):
        def ok(x, m=metric):
            return str(x[m]) == "1"
        gains = [k for k in newrows if k in refrows and ok(newrows[k]) and not ok(refrows[k])]
        losses = [k for k in newrows if k in refrows and ok(refrows[k]) and not ok(newrows[k])]
        out[metric] = {"gain": len(gains), "loss": len(losses),
                       "gain_ids": ["|".join(k) for k in sorted(gains)],
                       "loss_ids": ["|".join(k) for k in sorted(losses)]}
    # confirm ok/err transitions
    def cstate(x):
        if x["new"] != "confirm":
            return "none"
        return "ok" if str(x["equiv"]) == "1" else ("err" if str(x["equiv"]) == "0" else "na")
    trans = defaultdict(int)
    for k in newrows:
        if k in refrows:
            trans[(cstate(refrows[k]), cstate(newrows[k]))] += 1
    out["confirm_transitions"] = {f"{a}->{b}": v for (a, b), v in sorted(trans.items())}
    out["new_confirm_gain_ok"] = trans[("none", "ok")]
    out["new_confirm_loss_ok"] = trans[("ok", "none")]
    out["new_confirm_wrong"] = trans.get(("none", "err"), 0)
    out["removed_confirm_wrong"] = trans.get(("err", "none"), 0)
    return out


def frozen_map(sp, seed):
    base = D / "028" / "ZCode-A" / "eval28"
    out = {}
    for sub, fn in (("target", f"STRESS28_022F_{sp}_{seed}_target.csv"),
                    ("reg", f"STRESS28_022F_{sp}_{seed}_reg.csv")):
        for x in read_csv(base / fn):
            out[(x["set"], x["id"], x["pcm_sha256"])] = {
                "cand1": x["ref_cand1"], "cand2": x["ref_cand2"], "cand3": x["ref_cand3"],
                "new": x["ref_new"], "exact": x["ref_exact"], "equiv": x["ref_equiv"],
                "top3": x["ref_top3"], "score1": x["ref_score1"], "score2": x["ref_score2"],
                "score3": x["ref_score3"]}
    return out


def keyrows(rows):
    return {(x["set"], x["id"], x["pcm_sha256"]): x for x in rows}


def main():
    out = {"task": "030 ZCode-A", "kind": "compare30", "selection_fold": "S02_1401", "arms": {}}
    # selection dev98 + A/B/C
    dev = {}
    for arm in ("A", "B", "C"):
        rid = f"{arm}_S02_1401"
        rows = load_eval(rid, "dev98")
        if rows is None:
            continue
        dev[arm] = keyrows(rows)
        out["arms"][arm] = {"dev98": eval_metrics(rows)}
    if "A" in dev:
        for arm in ("B", "C"):
            if arm in dev and set(dev[arm]) == set(dev["A"]):
                out["arms"][arm]["dev98_paired_vs_A"] = paired_vs(dev["A"], dev[arm])
    # A reproduction check vs frozen 028 refs (target+reg)
    repro = {"target": None, "reg": None, "mismatches": []}
    for sub, setname in (("target", "S02"), ("reg", "regression")):
        rows = load_eval("A_S02_1401", setname)
        if rows is None:
            continue
        fm = frozen_map("S02", "1401")
        kr = keyrows(rows)
        key = "target" if sub == "target" else "reg"
        diffs = []
        for k, rr in kr.items():
            rr2 = fm.get((rr["set"], rr["id"], rr["pcm_sha256"]))
            if not rr2:
                continue
            for c in ("cand1", "cand2", "cand3", "new", "exact", "equiv", "top3"):
                if str(rr.get(c)) != str(rr2.get(c)):
                    diffs.append({"set": rr["set"], "id": rr["id"], "field": c,
                                  "ours": rr.get(c), "frozen": rr2.get(c)})
        repro[key] = {"n": len(rows), "n_frozen": len(fm) if sub == "target" else None,
                      "fields_compared": ["cand1", "cand2", "cand3", "new", "exact", "equiv", "top3"],
                      "diffs": len(diffs), "first": diffs[:5]}
        if diffs:
            repro["mismatches"].extend(diffs[:10])
    out["A_reproduction_vs_frozen"] = repro
    # full selection eval metrics + paired vs A on S02 target/regression
    for arm in ("A", "B", "C"):
        rid = f"{arm}_S02_1401"
        for setname in ("S02", "regression"):
            rows = load_eval(rid, setname)
            if rows is None:
                continue
            m = eval_metrics(rows)
            if setname == "regression":
                by = {}
                for s in sorted({x["set"] for x in rows}):
                    by[s] = eval_metrics([x for x in rows if x["set"] == s])
                out["arms"].setdefault(arm, {})["regression_by_set"] = by
            out["arms"].setdefault(arm, {})[setname] = m
    # paired B/C vs A on heldout S02 target + regression
    for arm in ("B", "C"):
        rid = f"{arm}_S02_1401"
        for setname in ("S02", "regression"):
            ra = load_eval("A_S02_1401", setname)
            rb = load_eval(rid, setname)
            if ra is not None and rb is not None:
                out["arms"][arm][f"{setname}_paired_vs_A"] = paired_vs(keyrows(ra), keyrows(rb))
    (HERE / "COMPARE30_SELECTION.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                                   encoding="utf-8")
    print(json.dumps({"arms": {k: {kk: vv for kk, vv in v.items() if "paired" not in kk and kk != "regression_by_set"}
                               for k, v in out["arms"].items()},
                      "A_repro_diffs": {k: (repro[k]["diffs"] if isinstance(repro[k], dict) else None)
                                        for k in ("target", "reg")}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
