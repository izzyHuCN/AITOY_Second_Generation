"""Smoke test unified032 helpers on S01 first rows using existing A/B/C s400 (D may be absent)."""
import copy
import json
import sys
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import unified032 as U  # noqa: E402


def main():
    torch.set_num_threads(1)
    coarse = U.load_coarse()
    cfg0 = U.core.cfg
    wide = copy.deepcopy(cfg0)
    wide["trim"]["abs_floor_rms"] = 0.005
    P7 = U.core.P7
    sp = "S01"
    cks = U.ckpt_map(sp, "1401")
    models = {}
    for arm in ("A", "B", "C"):
        if cks[arm].exists():
            m, _ = U.E24.strict_load(str(cks[arm]), "cpu")
            m.eval()
            models[arm] = m
    items = U.E27.human_items(sp)[:10]
    qp = {(x["fold"], x["group"], x["id"], x["pcm"]): x for x in U.read_csv(U.D / "031_总控验收" / "pairs.csv")}
    mism = []
    preds = []
    for it in items:
        feat = U.feature_for(it["pcm"], cfg0, wide, P7)
        row = {}
        for arm, m in models.items():
            lp = U.E27.forward(m, feat)
            keep = coarse(lp.numpy())[:32]
            p = U.score_lp32(lp, it, keep)
            row[arm] = {k: p[k] for k in ("cand1", "new", "exact", "equiv", "top3")}
            if arm in ("A", "B"):
                q = qp.get((sp, sp, it["id"], it["pcm_sha256"]))
                if q:
                    h = int(str(p["equiv"]) == "1")
                    vals = {arm: h}
                    vals["Ae" if arm == "A" else "Be"] = int(str(p["exact"]) == "1")
                    vals["Aok" if arm == "A" else "Bok"] = int(h and p["new"] == "confirm")
                    vals["Aerr" if arm == "A" else "Berr"] = int((1 - h) and p["new"] == "confirm")
                    for k, v in vals.items():
                        if str(v) != str(q[k]):
                            mism.append({"id": it["id"], "arm": arm, "field": k, "ours": v, "q": q[k]})
        preds.append({"id": it["id"], "arms": row})
    out = {"task": "032 ZCode-A", "kind": "smoke_unified32", "arms": sorted(models),
           "n": len(items), "q_mismatches": len(mism), "mismatches": mism, "predictions": preds}
    (HERE / "SMOKE_UNIFIED032.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                                encoding="utf-8")
    print(json.dumps({"arms": sorted(models), "n": len(items), "q_mismatches": len(mism),
                      "first": mism[:3]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
