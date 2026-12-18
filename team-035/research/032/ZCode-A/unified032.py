"""032 ZCode-A · unified K32 evaluation of A/B/C/D on four seed-1401 folds.

A = frozen 022F original, B = frozen 031 BAL, C = 032 C (new-voice no_tail synth6),
D = 032 D (C + colleague cap 8 in 13 real slots). All use the same chosen preprocessing
feature vector, same K32 coarse screen (027/fast.dll), same exact FP32 replay of 32 and
same action chain. Outputs per-row unified results (1656 items x 4 arms = 6624 model
outputs), verifies A/B against Q/031_总控验收/pairs.csv, and breaks down by requested
strata. Independent feature cache under 032/ZCode-A/evalcache.
"""
import copy
import csv
import ctypes as ct
import hashlib
import json
import re
import sys
import time
from collections import Counter, defaultdict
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
FOLDS = [("S01", "1401"), ("S02", "1401"), ("S03", "1401"), ("S04", "1401")]
ARMS = ("A", "B", "C", "D")


def sha_file(p):
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def read_csv(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def jl(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return [json.loads(l) for l in f if l.strip()]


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


def score_lp32(lp, x, keep):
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
    if len(ids):
        free = -float(F.ctc_loss(lp[:, None, :], ids, torch.tensor([len(lp)]),
                                 torch.tensor([len(ids)]), reduction="sum"))
    else:
        free = -float(F.ctc_loss(lp[:, None, :], torch.zeros(0, dtype=torch.long),
                                 torch.tensor([len(lp)]), torch.tensor([0]), reduction="sum"))
    regret = (free - float(raw[i])) / core.lens[i]
    tag, new, gap = core.action(lp, t, u, margin, spf, regret, float(score[i]))
    rec = {"cand1": t, "cand2": u, "cand3": core.lookup[core.lib[int(order[2])]],
           "new": new, "exact": "NA", "equiv": "NA", "top3": "NA"}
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


def ckpt_map(sp, seed):
    A = D / ("020/Codex/cached/redo/p1401_s400.pt" if sp == "S04"
             else f"022/ZCode-A/runs/{sp}_{seed}_s400.pt")
    return {
        "A": A,
        "B": D / "031" / "ZCode-A" / "runs" / f"BAL_{sp}_{seed}_s400.pt",
        "C": HERE / "runs" / f"C_{sp}_{seed}_s400.pt",
        "D": HERE / "runs" / f"D_{sp}_{seed}_s400.pt",
    }


def feature_for(pcm, cfg0, wide, P7):
    _, info = E23.recommend(pcm, cfg0, P7)
    trigger = bool(info.get("trigger"))
    peak = float(info.get("peak", 0.0))
    peak04 = trigger and peak < 0.04
    cfg = wide if peak04 else cfg0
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
    return feat


def metrics(rows):
    def eq(v):
        return str(v) == "1"
    actions = Counter(str(x.get("new", "")) for x in rows)
    return {"n": len(rows),
            "exact": sum(eq(x["exact"]) for x in rows),
            "equiv": sum(eq(x["equiv"]) for x in rows),
            "top3": sum(eq(x["top3"]) for x in rows),
            "confirm": actions.get("confirm", 0),
            "confirm_ok": sum(x["new"] == "confirm" and eq(x["equiv"]) for x in rows),
            "confirm_err": sum(x["new"] == "confirm" and str(x["equiv"]) == "0" for x in rows),
            "confirm_err_q": sum(x["new"] == "confirm" and not eq(x["equiv"]) for x in rows),
            "actions": dict(sorted(actions.items()))}


def main():
    torch.set_num_threads(1)
    coarse = load_coarse()
    cfg0 = core.cfg
    assert cfg0["trim"]["abs_floor_rms"] == 0.02
    wide = copy.deepcopy(cfg0)
    wide["trim"]["abs_floor_rms"] = 0.005
    P7 = core.P7
    vindex = {r["v_id"]: r for r in jl(D / "harness-desktop-005" / "corpus" / "v_index.jsonl")}
    # risk words from no_tail review notes
    risk_words = set()
    for r in read_csv(D / "031_总控验收" / "no_tail.csv"):
        if r["qc_notes"].startswith("high_risk_word"):
            for w in r["qc_notes"].split(":", 1)[1].split(","):
                w = re.sub(r"[^a-z]", "", w.lower())
                if w:
                    risk_words.add(w)
    all_rows = []
    fold_stats = {}
    for sp, seed in FOLDS:
        cks = ckpt_map(sp, seed)
        models = {}
        weights = {}
        for arm in ARMS:
            m, ck = E24.strict_load(str(cks[arm]), "cpu")
            m.eval()
            models[arm] = m
            weights[arm] = {"ckpt": str(cks[arm]), "weight_sha256": ck.get("weight_sha256"),
                            "file_sha256": sha_file(cks[arm]), "bytes": cks[arm].stat().st_size}
        items = E27.human_items(sp) + E24._sets_regression()
        rows = []
        for it in items:
            feat = feature_for(it["pcm"], cfg0, wide, P7)
            preds = {}
            for arm in ARMS:
                lp = E27.forward(models[arm], feat)
                keep = coarse(lp.numpy())[:32]
                preds[arm] = score_lp32(lp, it, keep)
            tid = it.get("ref_v")
            vi = vindex.get(tid, {}) if tid else {}
            text = (it.get("text") or vi.get("text") or it.get("answer") or "")
            toks = set(re.findall(r"[a-z]+", text.lower()))
            row = {"fold": sp, "group": it["set"], "id": it["id"], "pcm": it["pcm_sha256"],
                   "topic": vi.get("topic", ""), "followup": bool(vi.get("followup")) if vi else None,
                   "text": text, "word_risk": int(bool(toks & risk_words)) if (it["set"] == sp or tid) else ""}
            for arm in ARMS:
                p = preds[arm]
                row[arm + "_cand1"] = p["cand1"]
                row[arm + "_new"] = p["new"]
                row[arm + "_exact"] = p["exact"]
                row[arm + "_equiv"] = p["equiv"]
                row[arm + "_top3"] = p["top3"]
            # Q-style fields
            for arm in ("A", "B"):
                p = preds[arm]
                h = int(str(p["equiv"]) == "1")
                row[arm] = h
                row["Ae" if arm == "A" else "Be"] = int(str(p["exact"]) == "1")
                row[("Aok" if arm == "A" else "Bok")] = int(h and p["new"] == "confirm")
                # Q pairs.csv formula: (1-h)*confirm, so equiv=="NA" negatives count confirm as error
                row[("Aerr" if arm == "A" else "Berr")] = int((1 - h) and p["new"] == "confirm")
            row["gain"] = int(row["B"] > row["A"])
            row["loss"] = int(row["B"] < row["A"])
            rows.append(row)
        all_rows.extend(rows)
        # per fold/category summaries
        fs = {"weights": weights, "target": {}, "regression": {}}
        tgt = [x for x in rows if x["group"] == sp]
        reg = [x for x in rows if x["group"] != sp]
        for arm in ARMS:
            fs["target"][arm] = metrics([{"exact": x[f"{arm}_exact"], "equiv": x[f"{arm}_equiv"],
                                          "top3": x[f"{arm}_top3"], "new": x[f"{arm}_new"]} for x in tgt])
            fs["regression"][arm] = metrics([{"exact": x[f"{arm}_exact"], "equiv": x[f"{arm}_equiv"],
                                              "top3": x[f"{arm}_top3"], "new": x[f"{arm}_new"]} for x in reg])
        fold_stats[sp] = fs
        print(json.dumps({"fold": sp, "target": {a: fs["target"][a] for a in ARMS}}, ensure_ascii=False), flush=True)
    # write CSV
    cols = list(all_rows[0].keys())
    with (HERE / "UNIFIED032.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader(); w.writerows(all_rows)
    # verify A/B against Q pairs.csv
    qp = read_csv(D / "031_总控验收" / "pairs.csv")
    qmap = {(x["fold"], x["group"], x["id"], x["pcm"]): x for x in qp}
    mismatches = []
    for r in all_rows:
        k = (r["fold"], r["group"], r["id"], r["pcm"])
        q = qmap.get(k)
        if not q:
            mismatches.append({"key": k, "issue": "missing_in_Q"})
            continue
        for c in ("A", "B", "gain", "loss", "Ae", "Be", "Aok", "Bok", "Aerr", "Berr"):
            if str(r[c]) != str(q[c]):
                mismatches.append({"key": k, "field": c, "ours": r[c], "q": q[c]})
                if len(mismatches) > 50:
                    break
    # aggregates by arm and strata
    def arm_rows(scope, arm):
        if scope == "target":
            sub = [x for x in all_rows if x["group"] == x["fold"]]
        elif scope == "regression":
            sub = [x for x in all_rows if x["group"] != x["fold"]]
        else:
            sub = [x for x in all_rows if x["group"] == scope]
        return [{"exact": x[f"{arm}_exact"], "equiv": x[f"{arm}_equiv"], "top3": x[f"{arm}_top3"],
                 "new": x[f"{arm}_new"]} for x in sub]
    tgt_all = [x for x in all_rows if x["group"] == x["fold"]]
    strata = {}
    for key, fn in (
        ("all_target", lambda x: True),
        ("topic_情绪", lambda x: x["topic"] == "情绪"),
        ("topic_节日", lambda x: x["topic"] == "节日"),
        ("topic_科普", lambda x: x["topic"] == "科普"),
        ("first_question", lambda x: x["followup"] is False),
        ("followup", lambda x: x["followup"] is True),
        ("word_risk", lambda x: x["word_risk"] == 1),
        ("word_no_risk", lambda x: x["word_risk"] == 0),
    ):
        sub = [x for x in tgt_all if fn(x)]
        strata[key] = {"n": len(sub), "arms": {a: metrics([{"exact": x[f"{a}_exact"], "equiv": x[f"{a}_equiv"],
                                                             "top3": x[f"{a}_top3"], "new": x[f"{a}_new"]} for x in sub])
                                                for a in ARMS}}
    reg_strata = {}
    for s in ("user_orig", "user_para", "oos50", "public100"):
        sub = [x for x in all_rows if x["group"] == s]
        reg_strata[s] = {"n": len(sub), "arms": {a: metrics([{"exact": x[f"{a}_exact"], "equiv": x[f"{a}_equiv"],
                                                              "top3": x[f"{a}_top3"], "new": x[f"{a}_new"]} for x in sub])
                                                    for a in ARMS}}
    def trans(sub, a, b):
        eq = lambda x, k: int(str(x[f"{k}_equiv"]) == "1")
        ag = sum(eq(x, b) and not eq(x, a) for x in sub)
        lo = sum(eq(x, a) and not eq(x, b) for x in sub)
        eg = sum(int(str(x[f"{b}_exact"]) == "1") and not int(str(x[f"{a}_exact"]) == "1") for x in sub)
        el = sum(int(str(x[f"{a}_exact"]) == "1") and not int(str(x[f"{b}_exact"]) == "1") for x in sub)
        c_ok = lambda x, k: int(x[f"{k}_new"] == "confirm" and eq(x, k))
        c_err = lambda x, k: int(x[f"{k}_new"] == "confirm" and not eq(x, k))
        return {"n": len(sub), "equiv_a": sum(eq(x, a) for x in sub), "equiv_b": sum(eq(x, b) for x in sub),
                "equiv_gain": ag, "equiv_loss": lo, "equiv_net": ag - lo,
                "exact_a": sum(int(str(x[f"{a}_exact"]) == "1") for x in sub),
                "exact_b": sum(int(str(x[f"{b}_exact"]) == "1") for x in sub),
                "exact_gain": eg, "exact_loss": el,
                "confirm_ok_a": sum(c_ok(x, a) for x in sub),
                "confirm_ok_b": sum(c_ok(x, b) for x in sub),
                "confirm_err_q_a": sum(c_err(x, a) for x in sub),
                "confirm_err_q_b": sum(c_err(x, b) for x in sub),
                "confirm_gain": sum(int(x[f"{b}_new"] == "confirm") and not int(x[f"{a}_new"] == "confirm") for x in sub),
                "confirm_lost": sum(int(x[f"{a}_new"] == "confirm") and not int(x[f"{b}_new"] == "confirm") for x in sub)}
    transitions = {}
    for a, b in (("A", "B"), ("B", "C"), ("C", "D"), ("B", "D")):
        t = {"all_target": trans(tgt_all, a, b),
             "by_fold_target": {sp: trans([x for x in tgt_all if x["fold"] == sp], a, b) for sp in ("S01", "S02", "S03", "S04")},
             "regression_all": trans([x for x in all_rows if x["group"] != x["fold"]], a, b)}
        for s in ("user_orig", "user_para", "oos50", "public100"):
            t[s] = trans([x for x in all_rows if x["group"] == s], a, b)
        transitions[f"{a}_to_{b}"] = t
    totals_target = {a: metrics([{"exact": x[f"{a}_exact"], "equiv": x[f"{a}_equiv"],
                                  "top3": x[f"{a}_top3"], "new": x[f"{a}_new"]} for x in tgt_all])
                     for a in ARMS}
    totals_regression = {a: metrics([{"exact": x[f"{a}_exact"], "equiv": x[f"{a}_equiv"],
                                      "top3": x[f"{a}_top3"], "new": x[f"{a}_new"]}
                                     for x in all_rows if x["group"] != x["fold"]])
                         for a in ARMS}
    out = {"task": "032 ZCode-A", "kind": "unified032", "arms": list(ARMS), "folds": fold_stats,
           "q_pairs_rows": len(qp), "unified_rows": len(all_rows),
           "q_pairs_mismatches": len(mismatches), "q_pairs_first_mismatches": mismatches[:10],
           "totals_target": totals_target, "totals_regression": totals_regression,
           "transitions": transitions,
           "strata_target": strata, "strata_regression": reg_strata,
           "risk_word_count": len(risk_words),
           "wall_s": None}
    out["all_ok"] = (len(all_rows) == len(qp) == 1656 and not mismatches)
    (HERE / "UNIFIED032.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"rows": len(all_rows), "q_rows": len(qp), "q_mismatches": len(mismatches),
                      "first": mismatches[:3], "all_ok": out["all_ok"],
                      "strata": {k: {a: strata[k]["arms"][a]["equiv"] for a in ARMS}
                                 for k in ("all_target", "topic_情绪", "topic_节日", "topic_科普",
                                           "first_question", "followup", "word_risk")},
                      "regression": {s: {a: reg_strata[s]["arms"][a]["confirm"] for a in ARMS}
                                     for s in reg_strata}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
