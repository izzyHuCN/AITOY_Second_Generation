"""028 ZCode-A · small-batch validation before the full stress test.

Recomputes full-1000 FP32 chosen-config results for a small mixed batch and
checks they match the frozen verified CSVs; then checks Q's 32-sentence replay
matches the recomputed full result. Only after this passes do we reuse the
frozen float CSVs for the 3200-output full run.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common28 as C  # noqa: E402
import stress28 as S28  # noqa: E402

E24 = S28.E24
E27 = S28.E27


def main():
    torch.set_num_threads(1)
    C.verify_q()
    coarse, names = S28.load_coarse()
    items = {sp: E27.human_items(sp) for sp in ("S01", "S02", "S03", "S04")}
    reg_items = E24._sets_regression()
    reg_by_key = {(x["set"], x["pcm_sha256"]): x for x in reg_items}
    specs = [s for s in C.model_specs("F") if s["model"] == "022F_S01_1401"] + \
            [s for s in C.model_specs("C250") if s["model"] == "C250_S01_1401"]
    cases = []
    for spec in specs:
        ref_t, _ = C.load_ref(spec, "target")
        ref_r, _ = C.load_ref(spec, "reg")
        t_items = items[spec["speaker"]]
        p04 = [x for x in t_items if ref_t[(spec["speaker"], x["pcm_sha256"])]["peak04"] == "1"][:4]
        p00 = [x for x in t_items if ref_t[(spec["speaker"], x["pcm_sha256"])]["peak04"] == "0"][:4]
        chosen_items = p04 + p00
        for st in ("user_orig", "user_para", "oos50", "public100"):
            xs = [x for x in reg_items if x["set"] == st]
            chosen_items.append(xs[0])
            if st in ("oos50", "public100"):
                chosen_items.append(xs[1])
        model, ck = E24.strict_load(spec["ckpt"], "cpu")
        model.eval()
        wsha = ck.get("weight_sha256")
        for it in chosen_items:
            key = (it["set"], it["pcm_sha256"])
            if it["set"] == spec["speaker"]:
                ref = S28.normalize_ref_row(ref_t[key])
            else:
                ref = S28.normalize_ref_row(ref_r[key])
            fe = S28.feature_entry(it["pcm"])
            cfg_bad = int((fe["trigger"] != ref["trigger"]) or (fe["peak04"] != ref["peak04"])
                          or abs(fe["peak"] - ref["peak"]) > 1e-4 or abs(fe["p20"] - ref["p20"]) > 1e-4)
            lp = E27.forward(model, fe["feat"])
            full = S28.pred_to_row(S28.score_full(lp, it))
            order, _ = coarse(lp.numpy())
            keep = order[:32]
            short, nfin = S28.score_short(lp, keep, it)
            short = S28.pred_to_row(short)
            dfull = S28.compare_rows(ref, full)
            dshort = S28.compare_rows(ref, short)
            dsf = S28.compare_rows(full, short)
            cases.append({"model": spec["model"], "weight_sha256": wsha, "set": it["set"],
                          "id": it["id"], "pcm_sha256": it["pcm_sha256"],
                          "config_floor": fe["config_floor"], "peak04": fe["peak04"],
                          "config_mismatch": cfg_bad,
                          "full_vs_ref": dfull, "short_vs_ref": dshort, "short_vs_full": dsf,
                          "max_score_diff_full_ref": dfull["score_max_abs_diff"],
                          "max_score_diff_short_ref": dshort["score_max_abs_diff"],
                          "max_score_diff_short_full": dsf["score_max_abs_diff"]})
    def tot(key):
        return {k: sum(int(c[key][k]) for c in cases) for k in ("diff_first", "diff_top2", "diff_top3", "diff_action")}
    out = {"task": "028 ZCode-A", "kind": "pilot",
           "n_cases": len(cases), "models": [s["model"] for s in specs],
           "config_mismatches": sum(c["config_mismatch"] for c in cases),
           "full_vs_ref": tot("full_vs_ref"), "short_vs_ref": tot("short_vs_ref"),
           "short_vs_full": tot("short_vs_full"),
           "max_score_diff_full_ref": max(c["max_score_diff_full_ref"] for c in cases),
           "max_score_diff_short_ref": max(c["max_score_diff_short_ref"] for c in cases),
           "max_score_diff_short_full": max(c["max_score_diff_short_full"] for c in cases),
           "cases": cases}
    (HERE / "PILOT_028.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("n_cases", "config_mismatches", "full_vs_ref", "short_vs_ref",
                                          "short_vs_full", "max_score_diff_full_ref",
                                          "max_score_diff_short_full")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
