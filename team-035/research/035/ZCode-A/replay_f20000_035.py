"""035 ZCode-A · reproduce Q/replay20.csv (1014 rows) with raw F20000 public weight,
same chosen feature/K32/action stack; verify 586/800 equiv, 542 exact, 226/6 confirm."""
import copy
import csv
import hashlib
import json
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common35 as C  # noqa: E402


def main():
    torch.set_num_threads(1)
    t0 = time.time()
    model, ck = C.load_f20000()
    model.eval()
    coarse = C.U32.load_coarse()
    cfg0 = C.CORE.cfg
    assert cfg0["trim"]["abs_floor_rms"] == 0.02
    wide = copy.deepcopy(cfg0)
    wide["trim"]["abs_floor_rms"] = 0.005
    P7 = C.CORE.P7
    core = C.CORE
    ctc = C.T22.ctcscore
    qrows = C.csvrows(C.Q / "replay20.csv")
    qmap = {(x["group"], x["pcm"], x["id"]): x for x in qrows}

    def truth(v):
        return (core.v[v]["意图"], core.v[v]["英文回答"].strip())
    items = [x for s in ("S01", "S02", "S03", "S04") for x in C.U32.E27.human_items(s)] + \
            C.U32.E24._sets_regression()
    rows = []
    mismatches = []
    for it in items:
        pcm = it["pcm"]
        feat, peak04, peak, trigger = C.feature_for(pcm, cfg0, wide, P7)
        lp = C.C33.forward_logp(model, feat)
        Tlog = int(lp.shape[0])
        if Tlog != model.conv_len(int(feat.shape[0])):
            raise SystemExit("length mismatch")
        keep = coarse(lp.numpy())[:32]
        raw = ctc.batch_scores(lp, [core.lib[int(i)] for i in keep], "cpu")[0].astype(float)
        L = core.lens[keep]
        score = raw / L
        order2 = np.argsort(-score)[:2]
        i, j = int(order2[0]), int(order2[1])
        t = core.lookup[core.lib[int(keep[i])]]
        u = core.lookup[core.lib[int(keep[j])]]
        margin = float(score[i] - score[j])
        spf = float(raw[i] / len(lp))
        ids = lp.argmax(-1).unique_consecutive()
        ids = ids[ids != 0]
        if len(ids):
            free = -float(torch.nn.functional.ctc_loss(
                lp[:, None, :], ids, torch.tensor([len(lp)]), torch.tensor([len(ids)]),
                reduction="sum"))
        else:
            free = -float(torch.nn.functional.ctc_loss(
                lp[:, None, :], torch.zeros(0, dtype=torch.long), torch.tensor([len(lp)]),
                torch.tensor([0]), reduction="sum"))
        regret = float((free - raw[i]) / L[i])
        tag, act, gap = core.action(lp, t, u, margin, spf, regret, float(score[i]))
        if it.get("ref_v"):
            gold = truth(it["ref_v"])
            hit = int(truth(t) == gold)
            exact = int(t == it["ref_v"])
        else:
            gold = (it.get("intent"), (it.get("answer") or "").strip())
            hit = int(truth(t) == gold)
            exact = 0
        k = hashlib.sha256(pcm.tobytes()).hexdigest()
        ft = ctc.greedy(lp)
        rec = {"group": it["set"], "pcm": k, "id": it["id"], "top": t,
               "hit": hit, "exact": exact, "action": act, "free_text": ft,
               "second": u, "margin": margin, "spf": spf, "regret": regret,
               "peak04": int(peak04), "peak": round(float(peak), 6)}
        rows.append(rec)
        q = qmap.get((rec["group"], rec["pcm"], rec["id"]))
        if q is None:
            mismatches.append({"key": [rec["group"], rec["pcm"], rec["id"]], "issue": "missing_in_Q"})
        else:
            for fld in ("top", "hit", "exact", "action", "free_text", "second"):
                if str(rec[fld]) != str(q[fld]):
                    mismatches.append({"key": [rec["group"], rec["pcm"], rec["id"]],
                                       "field": fld, "ours": rec[fld], "q": q[fld]})
            for fld in ("margin", "spf", "regret"):
                if abs(float(rec[fld]) - float(q[fld])) > 1e-6:
                    mismatches.append({"key": [rec["group"], rec["pcm"], rec["id"]],
                                       "field": fld, "ours": rec[fld], "q": q[fld]})
    cols = list(rows[0].keys())
    with (HERE / "REPLAY_F20000_035_ROWS.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader(); w.writerows(rows)
    by_group = {}
    for g in sorted(set(x["group"] for x in rows)):
        sub = [x for x in rows if x["group"] == g]
        by_group[g] = {"n": len(sub), "hit": sum(x["hit"] for x in sub),
                       "exact": sum(x["exact"] for x in sub),
                       "confirm_ok": sum(x["action"] == "confirm" and x["hit"] for x in sub),
                       "confirm_err": sum(x["action"] == "confirm" and not x["hit"] for x in sub),
                       "actions": dict(Counter(x["action"] for x in sub))}
    target_hit = sum(by_group[g]["hit"] for g in ("S01", "S02", "S03", "S04"))
    target_exact = sum(by_group[g]["exact"] for g in ("S01", "S02", "S03", "S04"))
    target_cok = sum(by_group[g]["confirm_ok"] for g in ("S01", "S02", "S03", "S04"))
    target_cerr = sum(by_group[g]["confirm_err"] for g in ("S01", "S02", "S03", "S04"))
    out = {"task": "035 ZCode-A", "kind": "replay_f20000_replay20_repro",
           "rows": len(rows), "q_rows": len(qrows),
           "q_mismatches": len(mismatches), "q_first_mismatches": mismatches[:10],
           "target4_hit": target_hit, "target4_exact": target_exact,
           "target4_confirm_ok": target_cok, "target4_confirm_err": target_cerr,
           "expected_586_542_226_6": (target_hit == 586 and target_exact == 542 and
                                      target_cok == 226 and target_cerr == 6),
           "by_group": by_group, "peak04_items": sum(x["peak04"] for x in rows),
           "wall_s": round(time.time() - t0, 2),
           "all_ok": len(rows) == 1014 == len(qrows) and not mismatches and
                     (target_hit, target_exact, target_cok, target_cerr) == (586, 542, 226, 6)}
    (HERE / "REPLAY_F20000_035.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                                 encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "rows": len(rows), "q_mismatches": len(mismatches),
                      "first": mismatches[:3], "target4": [target_hit, target_exact, target_cok, target_cerr],
                      "by_group": by_group}, ensure_ascii=False))


if __name__ == "__main__":
    main()
