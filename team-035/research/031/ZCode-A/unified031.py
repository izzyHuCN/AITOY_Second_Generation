"""031 ZCode-A · unified stack verification of frozen 022F A vs 030B B on the
four existing folds (S01_1401, S02_1401, S03_1401, S04_1402), 200 heldout +
214 regression each = 1656 items x 2 arms = 3312 rows.

One preprocessing path (chosen peak04 wide/cfg0), one K32 coarse screen
(027/fast.dll), exact FP32 replay of those 32, one eval23/core action chain.
Independent feature cache under 031/ZCode-A.
"""
import copy
import csv
import ctypes as ct
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(D / "027" / "ZCode-A"))
import eval27 as E27  # noqa: E402

E23 = E27.E23
E24 = E27.E24
core = E23.core
ctcscore = core.ctcscore
Q27 = D / "027_总控验收"
FAST_SHA = "64b456a88345cd3c9b4c2e987d18cbaf917801f27b2d4a742e44dd7ee451ed01"
FOLDS = [("S01", "1401"), ("S02", "1401"), ("S03", "1401"), ("S04", "1402")]


def sha_file(p):
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def read_csv(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def load_coarse():
    if sha_file(Q27 / "fast.dll") != FAST_SHA:
        raise SystemExit("fast.dll sha mismatch")
    src = D / "013" / "ZCode-B" / "inputs"
    with (src / "labels.tsv").open(encoding="utf-8-sig", newline="") as f:
        names = [r["v_id"] for r in csv.DictReader(f, delimiter="\t")]
    with (src / "labels.bin").open("rb") as f:
        assert f.read(4) == b"CLB1" and int.from_bytes(f.read(4), "little") == 1000
        seq = [np.frombuffer(f.read(4 * int.from_bytes(f.read(4), "little")), dtype="<i4").copy()
               for _ in range(1000)]
    assert [core.lookup[x] for x in core.lib] == names
    length = np.array([len(a) for a in seq], dtype=np.int64)
    labels = np.concatenate(seq).astype("u1")
    off = np.array([0] + list(np.cumsum(length)), np.int32)
    rep = np.array([sum(a[1:] == a[:-1]) for a in seq], dtype=np.int64)
    fn = ct.CDLL(str(Q27 / "fast.dll")).shortlist
    fn.restype = ct.c_int
    ptr = lambda a: ct.c_void_p(a.ctypes.data)
    pack = lambda x: np.ascontiguousarray(np.rint(x * 256).clip(-32767, 0), np.int16)

    def coarse(lp_np):
        assert lp_np.shape[1] == 29 and np.isfinite(lp_np).all()
        x = pack(lp_np)
        stay = pack(np.logaddexp(lp_np, lp_np[:, :1]))
        scores = np.empty(1000, np.int32)
        rc = fn(ptr(x), ptr(stay), int(len(x)), ptr(labels), ptr(off), 1000, ptr(scores))
        if rc != 0:
            raise SystemExit(f"fast.dll rc={rc}")
        s = scores / length
        s[length + rep > len(x)] = -np.inf
        return np.argsort(-s, kind="stable")
    return coarse


def score_lp31(lp, x, keep):
    raw_sub = ctcscore.batch_scores(lp, [core.lib[int(i)] for i in keep], "cpu")[0]
    raw = np.full(1000, -np.inf, np.float32)
    raw[keep] = raw_sub
    score = raw / core.lens
    order = np.argsort(score)[::-1]
    i, j = int(order[0]), int(order[1])
    t, u = core.lookup[core.lib[i]], core.lookup[core.lib[j]]
    margin = float(score[i] - score[j])
    spf = float(raw[i]) / len(lp)
    ids = lp.argmax(-1).unique_consecutive()
    ids = ids[ids != 0]
    greedy = ctcscore.greedy(lp)
    if len(ids):
        free = -float(F.ctc_loss(lp[:, None, :], ids, torch.tensor([len(lp)]),
                                 torch.tensor([len(ids)]), reduction="sum"))
    else:
        free = -float(F.ctc_loss(lp[:, None, :], torch.zeros(0, dtype=torch.long),
                                 torch.tensor([len(lp)]), torch.tensor([0]), reduction="sum"))
    regret = (free - float(raw[i])) / core.lens[i]
    base = int(margin >= 0.50 and spf >= -1.1)
    tag, new, gap = core.action(lp, t, u, margin, spf, regret, float(score[i]))
    rec = {"cand1": t, "cand2": u, "cand3": core.lookup[core.lib[int(order[2])]],
           "score1": float(score[i]), "score2": float(score[j]), "score3": float(score[order[2]]),
           "margin": margin, "spf": spf, "old": tag, "new": new,
           "exact": "NA", "equiv": "NA", "top3": "NA"}
    task_id = x.get("ref_v")
    if task_id is not None:
        truth = core.v[task_id]
        ri, ra = truth["意图"], truth["英文回答"].strip()

        def same(tid):
            xx = core.v[tid]
            return xx["意图"] == ri and xx["英文回答"].strip() == ra
        rec["exact"] = int(t == task_id)
        rec["equiv"] = int(same(t))
        rec["top3"] = int(any(same(core.lookup[core.lib[int(k)]]) for k in order[:3]))
    elif x.get("intent") is not None and x.get("answer") is not None:
        ra = x["answer"].strip()

        def same(tid):
            xx = core.v[tid]
            return xx["意图"] == x["intent"] and xx["英文回答"].strip() == ra
        rec["equiv"] = int(same(t))
        rec["top3"] = int(any(same(core.lookup[core.lib[int(k)]]) for k in order[:3]))
    return rec


def feature_for(pcm, cfg0, wide, P7):
    _, info = E23.recommend(pcm, cfg0, P7)
    trigger = bool(info.get("trigger"))
    peak = float(info.get("peak", 0.0))
    peak04 = trigger and peak < 0.04
    cfg = wide if peak04 else cfg0
    # independent cache under 031/ZCode-A
    cache_dir = HERE / "evalcache"
    cache_dir.mkdir(exist_ok=True)
    key = hashlib.sha256(pcm.tobytes()).hexdigest() + f"__{cfg0['param_hash']}__{cfg['trim']['abs_floor_rms']}"
    p = cache_dir / (key + ".npy")
    if p.exists():
        feat = torch.from_numpy(np.load(p))
    else:
        feat = P7.process(pcm, cfg)["feat"]
        tmp = cache_dir / (key + ".tmp.npy")
        np.save(tmp, feat.detach().cpu().numpy().astype(np.float32))
        tmp.replace(p)
    return feat, {"trigger": int(trigger), "peak": round(peak, 6), "peak04": int(peak04),
                  "floor": 0.005 if peak04 else 0.02}


def load_ref_a(sp, seed):
    out = {}
    base = D / "028" / "ZCode-A" / "eval28"
    for fn in (f"STRESS28_022F_{sp}_{seed}_target.csv", f"STRESS28_022F_{sp}_{seed}_reg.csv"):
        for x in read_csv(base / fn):
            out[(x["set"], x["id"], x["pcm_sha256"])] = {
                "cand1": x["ref_cand1"], "cand2": x["ref_cand2"], "cand3": x["ref_cand3"],
                "new": x["ref_new"], "exact": x["ref_exact"], "equiv": x["ref_equiv"],
                "top3": x["ref_top3"], "score1": float(x["ref_score1"])}
    return out


def load_ref_b(sp, seed):
    out = {}
    base = D / "030" / "ZCode-A"
    for fn in (f"EVAL30_B_{sp}_{seed}_{sp}.csv", f"EVAL30_B_{sp}_{seed}_regression.csv"):
        for x in read_csv(base / fn):
            out[(x["set"], x["id"], x["pcm_sha256"])] = {
                "cand1": x["cand1"], "cand2": x["cand2"], "cand3": x["cand3"],
                "new": x["new"], "exact": x["exact"], "equiv": x["equiv"], "top3": x["top3"],
                "score1": float(x["score1"])}
    return out


def metrics(rows):
    eq = lambda v: str(v) == "1"
    return {"n": len(rows), "exact": sum(eq(x["exact"]) for x in rows),
            "equiv": sum(eq(x["equiv"]) for x in rows),
            "top3": sum(eq(x["top3"]) for x in rows),
            "confirm": sum(x["new"] == "confirm" for x in rows),
            "confirm_ok": sum(x["new"] == "confirm" and eq(x["equiv"]) for x in rows),
            "confirm_err": sum(x["new"] == "confirm" and str(x["equiv"]) == "0" for x in rows)}


def main():
    torch.set_num_threads(1)
    coarse = load_coarse()
    cfg0 = core.cfg
    assert cfg0["trim"]["abs_floor_rms"] == 0.02
    wide = copy.deepcopy(cfg0)
    wide["trim"]["abs_floor_rms"] = 0.005
    P7 = core.P7
    out = {"task": "031 ZCode-A", "kind": "unified_pair_verify",
           "folds": {}, "problems": [], "q_paired_verify": {}}
    all_rows = []
    t0 = time.time()
    for sp, seed in FOLDS:
        A_spec = ("022/ZCode-A/runs" if sp != "S04" else "020/Codex/cached/redo")
        A_ckpt = D / "022" / "ZCode-A" / "runs" / f"{sp}_{seed}_s400.pt"
        if sp == "S04":
            A_ckpt = D / "020" / "Codex" / "cached" / "redo" / f"p{seed}_s400.pt"
        B_ckpt = D / "030" / "ZCode-A" / "runs" / f"B_{sp}_{seed}_s400.pt"
        mA, ckA = E24.strict_load(str(A_ckpt), "cpu")
        mB, ckB = E24.strict_load(str(B_ckpt), "cpu")
        mA.eval(); mB.eval()
        items = E27.human_items(sp) + E24._sets_regression()
        refA = load_ref_a(sp, seed)
        refB = load_ref_b(sp, seed)
        rows = []
        dict_mismatch = {"A": 0, "B": 0}
        score_diffs = {"A": 0.0, "B": 0.0}
        for it in items:
            key = (it["set"], it["id"], it["pcm_sha256"])
            feat, fmeta = feature_for(it["pcm"], cfg0, wide, P7)
            preds = {}
            for arm, model, ref in (("A", mA, refA), ("B", mB, refB)):
                lp = E27.forward(model, feat)
                keep = coarse(lp.numpy())[:32]
                pred = score_lp31(lp, it, keep)
                preds[arm] = pred
                rr = ref[key]
                for c in ("cand1", "cand2", "cand3", "new", "exact", "equiv", "top3"):
                    if str(pred[c]) != str(rr[c]):
                        dict_mismatch[arm] += 1
                        if len(out["problems"]) < 20:
                            out["problems"].append({"fold": f"{sp}_{seed}", "arm": arm, "id": it["id"],
                                                    "set": it["set"], "field": c,
                                                    "unified": pred[c], "ref": rr[c]})
                if pred["cand1"] == rr["cand1"]:
                    score_diffs[arm] = max(score_diffs[arm], abs(pred["score1"] - rr["score1"]))
            rows.append({"fold": f"{sp}_{seed}", "speaker": sp, "seed": seed, "set": it["set"],
                         "id": it["id"], "pcm_sha256": it["pcm_sha256"],
                         "A_cand1": preds["A"]["cand1"], "A_new": preds["A"]["new"],
                         "A_exact": preds["A"]["exact"], "A_equiv": preds["A"]["equiv"], "A_top3": preds["A"]["top3"],
                         "B_cand1": preds["B"]["cand1"], "B_new": preds["B"]["new"],
                         "B_exact": preds["B"]["exact"], "B_equiv": preds["B"]["equiv"], "B_top3": preds["B"]["top3"]})
        tgt = [r for r in rows if r["set"] == sp]
        reg = [r for r in rows if r["set"] != sp]
        mA_m = metrics([{"exact": r["A_exact"], "equiv": r["A_equiv"], "top3": r["A_top3"],
                         "new": r["A_new"]} for r in tgt])
        mB_m = metrics([{"exact": r["B_exact"], "equiv": r["B_equiv"], "top3": r["B_top3"],
                         "new": r["B_new"]} for r in tgt])
        gain = sum(str(r["A_equiv"]) == "0" and str(r["B_equiv"]) == "1" for r in tgt)
        loss = sum(str(r["A_equiv"]) == "1" and str(r["B_equiv"]) == "0" for r in tgt)
        rec = {"A_ckpt": str(A_ckpt), "B_ckpt": str(B_ckpt),
               "A_weight_sha256": ckA.get("weight_sha256"), "B_weight_sha256": ckB.get("weight_sha256"),
               "n_items": len(rows), "target": {"A": mA_m, "B": mB_m, "gain": gain, "loss": loss},
               "regression": {"A": metrics([{"exact": r["A_exact"], "equiv": r["A_equiv"], "top3": r["A_top3"], "new": r["A_new"]} for r in reg]),
                              "B": metrics([{"exact": r["B_exact"], "equiv": r["B_equiv"], "top3": r["B_top3"], "new": r["B_new"]} for r in reg])},
               "ref_mismatch_fields": dict_mismatch, "score1_max_abs_diff_on_same_cand1": score_diffs,
               "unique_target_pcm": len({r["pcm_sha256"] for r in tgt})}
        out["folds"][f"{sp}_{seed}"] = rec
        print(json.dumps({"fold": f"{sp}_{seed}", "target_A": mA_m, "target_B": mB_m,
                          "gain": gain, "loss": loss, "mismatch": dict_mismatch}, ensure_ascii=False), flush=True)
        all_rows.extend(rows)
    # totals from target 800x2
    all_t = [r for r in all_rows if r["set"] == r["speaker"]]
    tot = {"A": metrics([{"exact": r["A_exact"], "equiv": r["A_equiv"], "top3": r["A_top3"], "new": r["A_new"]} for r in all_t]),
           "B": metrics([{"exact": r["B_exact"], "equiv": r["B_equiv"], "top3": r["B_top3"], "new": r["B_new"]} for r in all_t]),
           "gain": sum(str(r["A_equiv"]) == "0" and str(r["B_equiv"]) == "1" for r in all_t),
           "loss": sum(str(r["A_equiv"]) == "1" and str(r["B_equiv"]) == "0" for r in all_t)}
    out["totals_target4fold"] = tot
    qp = read_csv(D / "030_总控验收" / "paired.csv")
    qsum = {"Ahit": sum(int(x["Ahit"]) for x in qp), "Aexact": sum(int(x["Aexact"]) for x in qp),
            "Aok": sum(int(x["Aok"]) for x in qp), "Awrong": sum(int(x["Awrong"]) for x in qp),
            "Bhit": sum(int(x["Bhit"]) for x in qp), "Bexact": sum(int(x["Bexact"]) for x in qp),
            "Bok": sum(int(x["Bok"]) for x in qp), "Bwrong": sum(int(x["Bwrong"]) for x in qp),
            "gain": sum(int(x["gain"]) for x in qp), "loss": sum(int(x["loss"]) for x in qp)}
    out["q_paired_verify"] = {"q_totals": qsum,
                              "unified_totals": {"Ahit": tot["A"]["equiv"], "Aexact": tot["A"]["exact"],
                                                 "Aok": tot["A"]["confirm_ok"], "Awrong": tot["A"]["confirm_err"],
                                                 "Bhit": tot["B"]["equiv"], "Bexact": tot["B"]["exact"],
                                                 "Bok": tot["B"]["confirm_ok"], "Bwrong": tot["B"]["confirm_err"],
                                                 "gain": tot["gain"], "loss": tot["loss"]}}
    qv = out["q_paired_verify"]
    out["q_paired_verify"]["matches_q"] = all(
        qv["q_totals"][k] == qv["unified_totals"][k] for k in qv["q_totals"])
    # write CSV
    if all_rows:
        with (HERE / "UNIFIED031.csv").open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
            w.writeheader(); w.writerows(all_rows)
    out["rows"] = len(all_rows)
    out["wall_s"] = round(time.time() - t0, 1)
    out["all_ok"] = (len(all_rows) == 3312 and out["q_paired_verify"]["matches_q"]
                     and all(v["ref_mismatch_fields"] == {"A": 0, "B": 0} for v in out["folds"].values()))
    (HERE / "UNIFIED031.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "totals": tot, "q_verify": out["q_paired_verify"],
                      "problems": out["problems"][:5], "rows": len(all_rows), "wall_s": out["wall_s"]},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
