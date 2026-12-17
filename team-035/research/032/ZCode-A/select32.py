"""032 ZCode-A · training-internal unseen-real-person fold selection/checkpoint curve.

The four speaker-heldout folds (S01-S04, each 200 utterances whose speaker is entirely
absent from that fold's training) are reported as unseen-real-person folds. Regression
sets (user_orig/user_para/oos50/public100) are NOT used here; they stay post-lock only.
Evaluates C/D checkpoints at 100/200/400 on the 4x200 heldout sets; s400/A/B are loaded
from UNIFIED032.csv (same K32 chosen stack). Reports aggregate and leave-S04-out.
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
sys.path.insert(0, str(HERE))
import unified032 as U  # noqa: E402

FOLDS = ["S01", "S02", "S03", "S04"]
SEED = "1401"


def main():
    torch.set_num_threads(1)
    unified_csv = HERE / "UNIFIED032.csv"
    if not unified_csv.exists():
        raise SystemExit("run unified032.py first")
    # load s400/A/B target rows from unified csv
    base = {}
    with unified_csv.open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["group"] == r["fold"]:
                base[(r["fold"], r["id"], r["pcm"])] = r
    coarse = U.load_coarse()
    cfg0 = U.core.cfg
    wide = __import__("copy").deepcopy(cfg0)
    wide["trim"]["abs_floor_rms"] = 0.005
    P7 = U.core.P7
    models = {}
    items_by_fold = {}
    # evaluate C/D s100/s200 on target folds
    for sp in FOLDS:
        items = U.E27.human_items(sp)
        items_by_fold[sp] = items
    rows = []
    for sp in FOLDS:
        for arm in ("C", "D"):
            for step in (100, 200):
                ck = HERE / "runs" / f"{arm}_{sp}_{SEED}_s{step}.pt"
                if not ck.exists():
                    raise SystemExit(f"missing {ck}")
                m, meta = U.E24.strict_load(str(ck), "cpu")
                m.eval()
                for it in items_by_fold[sp]:
                    feat = U.feature_for(it["pcm"], cfg0, wide, P7)
                    lp = U.E27.forward(m, feat)
                    keep = coarse(lp.numpy())[:32]
                    p = U.score_lp32(lp, it, keep)
                    rows.append({"fold": sp, "group": sp, "id": it["id"], "pcm": it["pcm_sha256"],
                                 "model": f"{arm}_s{step}", "cand1": p["cand1"],
                                 "new": p["new"], "exact": p["exact"], "equiv": p["equiv"],
                                 "top3": p["top3"]})
        print(json.dumps({"fold": sp, "done": "100/200 C/D"}), flush=True)
    (HERE / "SELECTION032_CHECKPOINTS_100_200.csv").write_text(
        "", encoding="utf-8")  # overwritten below via normal writer
    cols = list(rows[0].keys())
    with (HERE / "SELECTION032_CHECKPOINTS_100_200.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader(); w.writerows(rows)
    # assemble per-model per-row for all models
    by_model = {}
    for arm in ("A", "B"):
        by_model[f"{arm}_s400"] = [{"fold": k[0], "id": k[1], "pcm": k[2],
                                    "exact": v[f"{arm}_exact"], "equiv": v[f"{arm}_equiv"],
                                    "top3": v[f"{arm}_top3"], "new": v[f"{arm}_new"]}
                                   for k, v in base.items()]
    for arm in ("C", "D"):
        by_model[f"{arm}_s400"] = [{"fold": k[0], "id": k[1], "pcm": k[2],
                                    "exact": v[f"{arm}_exact"], "equiv": v[f"{arm}_equiv"],
                                    "top3": v[f"{arm}_top3"], "new": v[f"{arm}_new"]}
                                   for k, v in base.items()]
        for step in (100, 200):
            by_model[f"{arm}_s{step}"] = [x for x in rows if x["model"] == f"{arm}_s{step}"]

    def summ(sub):
        m = U.metrics([{"exact": x["exact"], "equiv": x["equiv"], "top3": x["top3"],
                        "new": x["new"]} for x in sub])
        return m
    out = {"task": "032 ZCode-A", "kind": "selection032_unseen_real_person_folds",
           "definition": "four speaker-heldout folds S01-S04, 200 utterances each; the heldout "
                         "speaker's recordings are completely absent from that fold's training. "
                         "Only these unseen-in-training real-person folds are reported here; "
                         "regression sets are not used. s400 is pre-locked main metric.",
           "models": {}, "folds": list(FOLDS), "seed": SEED,
           "regression_sets_used": False,
           "all_ok": True, "untested": []}
    for mn, mrows in by_model.items():
        agg = summ(mrows)
        per_fold = {}
        for sp in FOLDS:
            sub = [x for x in mrows if x["fold"] == sp]
            per_fold[sp] = summ(sub)
        without_s04 = summ([x for x in mrows if x["fold"] != "S04"])
        out["models"][mn] = {"aggregate_4fold": agg, "per_fold": per_fold,
                             "without_S04": without_s04}
    # rank rule for C/D checkpoints on 4fold unseen-person equiv, tie-break confirm_err lower
    rank = {}
    for arm in ("C", "D"):
        cand = [(m, out["models"][f"{arm}_s{s}"]["aggregate_4fold"]["equiv"],
                 out["models"][f"{arm}_s{s}"]["aggregate_4fold"]["confirm_err_q"])
                for s in (100, 200, 400) for m in (f"{arm}_s{s}",)]
        cand_sorted = sorted(cand, key=lambda x: (-x[1], x[2], x[0]))
        rank[arm] = {"by_4fold_equiv_then_confirm_err": [c[0] for c in cand_sorted],
                     "best_if_selecting_now": cand_sorted[0][0],
                     "note": "report only; main metric locked at s400 before evaluation"}
    out["selection_rank"] = rank
    out["arms_at_locked_s400"] = {
        mn: {"aggregate_4fold": out["models"][mn]["aggregate_4fold"],
             "without_S04": out["models"][mn]["without_S04"]}
        for mn in ("A_s400", "B_s400", "C_s400", "D_s400")}
    out["all_ok"] = all(len(by_model[m]) == 800 for m in by_model)
    (HERE / "SELECTION032.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "rank": rank,
                      "locked400": {k: v["aggregate_4fold"]["equiv"]
                                    for k, v in out["arms_at_locked_s400"].items()},
                      "withoutS04": {k: v["without_S04"]["equiv"]
                                     for k, v in out["arms_at_locked_s400"].items()}},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
