"""035 ZCode-A · unified K32 evaluation: public F20000 raw (step 0), 034 F5adapt
(step 400), and 035 F20adapt (steps 50/100/200/400) on four 1401 folds.

Each fold 200 speaker-heldout target + 214 locked regression; same chosen feature,
same 027/fast.dll K32 coarse, same top-32 FP32 rescore and action chain. F20 raw is
one public weight evaluated once per unique item and applied to all four folds.
"""
import argparse
import copy
import csv
import hashlib
import json
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common35 as C  # noqa: E402

FOLDS = ("S01", "S02", "S03", "S04")
D34 = C.D / "034" / "ZCode-A"
EM_PAIRS_STRICT = {("EM-01", "EM-06"), ("EM-06", "EM-01")}
EM_PAIRS_EXT = {("EM-01", "EM-06"), ("EM-06", "EM-01"),
                ("EM-02", "EM-11"), ("EM-11", "EM-02"),
                ("EM-05", "EM-12"), ("EM-12", "EM-05")}
COARSE = None


def score_one(model, feat, it):
    with torch.no_grad():
        logits = model(feat.transpose(0, 1).unsqueeze(0))[0]
        lp = logits.log_softmax(-1)
    Tin = int(feat.shape[0]); Tlog = int(lp.shape[0])
    Lm = int(model.conv_len(Tin)); Lr = int(C.T22.conv_len(Tin))
    if not (Tlog == Lm == Lr == (Tin + 1) // 2):
        raise SystemExit(f"three-way length mismatch Tin={Tin} Tlog={Tlog} model={Lm} ref={Lr}")
    keep = COARSE(lp.numpy())[:32]
    p = C.U32.score_lp32(lp, it, keep)
    ls = C.C33.letter_stats(logits.detach().unsqueeze(0), [Tlog])
    p["letter"] = ls
    p["Tin"] = Tin; p["Tlog"] = Tlog
    return p


def make_row(fold, it, model, step, p, peak04, peak, trigger):
    ref_int = it.get("_ref_intent")
    pred_int = it.get("_vintent", {}).get(p["cand1"]) if it.get("_vintent") else None
    strict = int(ref_int in ("EM-01", "EM-06") and (ref_int, pred_int) in EM_PAIRS_STRICT)
    ext = int(bool(ref_int and pred_int and (ref_int, pred_int) in EM_PAIRS_EXT))
    return {
        "fold": fold, "group": it["set"], "id": it["id"], "pcm": it["pcm_sha256"],
        "model": model, "step": step,
        "topic": it["_topic"], "followup": it["_followup"], "word_risk": it["_word_risk"],
        "ref_intent": ref_int, "pred_intent": pred_int,
        "emotion_rev_strict": strict, "emotion_rev_ext": ext,
        "peak04": int(peak04), "peak": round(float(peak), 6), "trigger": int(trigger),
        "Tin": p["Tin"], "Tlog": p["Tlog"],
        "cand1": p["cand1"], "cand2": p["cand2"], "cand3": p["cand3"],
        "new": p["new"], "exact": p["exact"], "equiv": p["equiv"], "top3": p["top3"],
        "letter_frames": p["letter"]["frames"],
        "letter_letters": p["letter"]["letter_frames"],
        "letter_nonblank": p["letter"]["nonblank_frames"],
        "letter_space": p["letter"]["space_frames"],
        "utts_with_letter": 1 if p["letter"]["utts_with_letter"] > 0 else 0,
    }


def aggregate_metrics(rows, model, step, folds):
    base = [x for x in rows if x["model"] == model and int(x["step"]) == int(step)]
    out = {"metrics": {}, "per_fold": {}, "per_set": {}, "target_strata": {},
           "weak": {}, "emotion_reversal": {}}
    tgt = [x for x in base if x["group"] == x["fold"]]
    reg = [x for x in base if x["group"] != x["fold"]]
    out["metrics"]["target_all"] = C.metrics(tgt)
    out["metrics"]["regression_all"] = C.metrics(reg)
    for sp in folds:
        out["per_fold"][sp] = {
            "target": C.metrics([x for x in base if x["fold"] == sp and x["group"] == sp]),
            "regression": C.metrics([x for x in base if x["fold"] == sp and x["group"] != sp]),
        }
        for s in ("user_orig", "user_para", "oos50", "public100"):
            out["per_set"][f"{sp}_{s}"] = C.metrics(
                [x for x in base if x["fold"] == sp and x["group"] == s])
    for s in ("user_orig", "user_para", "oos50", "public100"):
        out["per_set"][f"all_{s}"] = C.metrics([x for x in base if x["group"] == s])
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
        strata[key] = C.metrics([x for x in tgt if fn(x)])
    out["target_strata"] = strata
    for scope, sel in (
        ("weak_target", lambda x: x["group"] == x["fold"] and x["peak04"] == 1),
        ("nonweak_target", lambda x: x["group"] == x["fold"] and x["peak04"] == 0),
    ):
        out["weak"][scope] = C.metrics([x for x in base if sel(x)])
    # emotion reversal count on target rows
    em_rows = [x for x in tgt if x["ref_intent"] in ("EM-01", "EM-06")]
    em_ext_rows = [x for x in tgt if x["ref_intent"] and x["ref_intent"].startswith("EM-")]
    out["emotion_reversal"] = {
        "strict_definition": "reference intent EM-01(sad) vs EM-06(happy) predicted as the other",
        "extended_definition": "also EM-02(angry)<->EM-11(calm down), EM-05(lonely)<->EM-12(alone)",
        "strict_ref_rows": len(em_rows),
        "strict_reversals": sum(x["emotion_rev_strict"] for x in em_rows),
        "strict_reversals_confirmed": sum(x["emotion_rev_strict"] and x["new"] == "confirm" for x in em_rows),
        "extended_ref_rows": len(em_ext_rows),
        "extended_reversals": sum(x["emotion_rev_ext"] for x in em_ext_rows),
        "extended_reversals_confirmed": sum(x["emotion_rev_ext"] and x["new"] == "confirm" for x in em_ext_rows),
    }
    return out


def main():
    global COARSE
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", default="EVAL35")
    args = ap.parse_args()
    torch.set_num_threads(1)
    t0 = time.time()
    COARSE = C.U32.load_coarse()
    CFG0 = C.CORE.cfg
    assert CFG0["trim"]["abs_floor_rms"] == 0.02
    WIDECFG = copy.deepcopy(CFG0); WIDECFG["trim"]["abs_floor_rms"] = 0.005
    P7 = C.CORE.P7
    vindex = {r["v_id"]: r for r in C.jl(C.D / "harness-desktop-005" / "corpus" / "v_index.jsonl")}
    vintent = {k: v["intent"] for k, v in vindex.items()}
    risk_words = set()
    for r in C.csvrows(C.D / "031_总控验收" / "no_tail.csv"):
        if r["qc_notes"].startswith("high_risk_word"):
            for w in r["qc_notes"].split(":", 1)[1].split(","):
                w = re.sub(r"[^a-z]", "", w.lower())
                if w:
                    risk_words.add(w)
    reg_base = C.U32.E24._sets_regression()
    items_by_fold = {}
    for sp in FOLDS:
        its = C.U32.E27.human_items(sp) + copy.deepcopy(reg_base)
        for it in its:
            tid = it.get("ref_v")
            vi = vindex.get(tid, {}) if tid else {}
            text = (it.get("text") or vi.get("text") or it.get("answer") or "")
            toks = set(re.findall(r"[a-z]+", text.lower()))
            it["_topic"] = vi.get("topic", "")
            it["_followup"] = vi.get("followup")
            it["_word_risk"] = int(bool(toks & risk_words)) if (it["set"] == sp or tid) else None
            it["_ref_intent"] = vi.get("intent") if tid else None
            it["_vintent"] = vintent
        items_by_fold[sp] = its
    rows = []
    weights = {}
    three_way = {"checked": 0, "mismatches": 0}
    # 1) F20 raw single weight: evaluate unique 1014 once, replicate per fold
    raw_model, _ = C.load_f20000()
    raw_model.eval()
    weights["F20_raw_s0"] = {"path": str(C.F20000_PATH), "file_sha256": C.F20000_FILE_SHA,
                             "weight_sha256": C.F20000_STATE_SHA, "bytes": C.F20000_PATH.stat().st_size,
                             "steps": 20000, "params": 109629}
    unique = {}
    for sp in FOLDS:
        for it in items_by_fold[sp]:
            key = (it["set"], it["id"], it["pcm_sha256"])
            if key not in unique:
                unique[key] = it
    raw_pred = {}
    for key, it in unique.items():
        feat, peak04, peak, trigger = C.feature_for(it["pcm"], CFG0, WIDECFG, P7)
        p = score_one(raw_model, feat, it)
        three_way["checked"] += 1
        raw_pred[key] = (p, peak04, peak, trigger)
    for sp in FOLDS:
        for it in items_by_fold[sp]:
            key = (it["set"], it["id"], it["pcm_sha256"])
            p, peak04, peak, trigger = raw_pred[key]
            rows.append(make_row(sp, it, "F20_raw", 0, p, peak04, peak, trigger))
    print(json.dumps({"done": "F20 raw unique", "unique": len(unique)}, ensure_ascii=False), flush=True)
    # 2) 034 F5adapt s400 per fold
    for sp in FOLDS:
        p_ck = D34 / "runs" / f"F5_{sp}_1401_s400.pt"
        model = C.build_narrow()
        ck = C.load_checkpoint(p_ck, model)
        weights[f"F5adapt_{sp}_s400"] = {"path": str(p_ck), "file_sha256": C.sha_file(p_ck),
                                         "weight_sha256": ck.get("weight_sha256"),
                                         "bytes": p_ck.stat().st_size, "steps": ck.get("steps"),
                                         "params": ck.get("params")}
        for it in items_by_fold[sp]:
            feat, peak04, peak, trigger = C.feature_for(it["pcm"], CFG0, WIDECFG, P7)
            p = score_one(model, feat, it)
            three_way["checked"] += 1
            rows.append(make_row(sp, it, "F5adapt", 400, p, peak04, peak, trigger))
        print(json.dumps({"done": f"F5adapt {sp} s400"}, ensure_ascii=False), flush=True)
    # 3) 035 F20adapt steps 50/100/200/400 per fold
    for sp in FOLDS:
        for step in (50, 100, 200, 400):
            p_ck = HERE / "runs" / f"F20_{sp}_1401_s{step}.pt"
            model = C.build_narrow()
            ck = C.load_checkpoint(p_ck, model)
            weights[f"F20adapt_{sp}_s{step}"] = {"path": str(p_ck), "file_sha256": C.sha_file(p_ck),
                                                 "weight_sha256": ck.get("weight_sha256"),
                                                 "bytes": p_ck.stat().st_size, "steps": ck.get("steps"),
                                                 "params": ck.get("params")}
            for it in items_by_fold[sp]:
                feat, peak04, peak, trigger = C.feature_for(it["pcm"], CFG0, WIDECFG, P7)
                p = score_one(model, feat, it)
                three_way["checked"] += 1
                rows.append(make_row(sp, it, "F20adapt", step, p, peak04, peak, trigger))
        print(json.dumps({"done": f"F20adapt {sp} s50/100/200/400"}, ensure_ascii=False), flush=True)
    cols = list(rows[0].keys())
    with (HERE / f"{args.prefix}_ROWS.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader(); w.writerows(rows)
    out = {"task": "035 ZCode-A", "kind": "eval35", "folds": list(FOLDS), "rows": len(rows),
           "three_way_asserts": three_way, "weights": weights,
           "regression_sets_used_for_tuning": False,
           "emotion_reversal_definitions": {
               "strict": "EM-01(sad) <-> EM-06(happy) predicted opposite",
               "extended": "also EM-02(angry)<->EM-11(calm down), EM-05(lonely)<->EM-12(alone)"},
           "model_specs": [("F20_raw", 0), ("F5adapt", 400),
                           ("F20adapt", 50), ("F20adapt", 100), ("F20adapt", 200), ("F20adapt", 400)],
           "results": {}, "paired": {}, "single_vs_perfold_weights": {}}
    for model, step in out["model_specs"]:
        out["results"][f"{model}_s{step}"] = aggregate_metrics(rows, model, step, FOLDS)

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
                "top3_a": sum(int(str(amap[k]["top3"]) == "1") for k in ks),
                "top3_b": sum(int(str(bmap[k]["top3"]) == "1") for k in ks),
                "confirm_ok_a": sum(amap[k]["new"] == "confirm" and eq(amap[k]) for k in ks),
                "confirm_ok_b": sum(bmap[k]["new"] == "confirm" and eq(bmap[k]) for k in ks),
                "confirm_err_q_a": sum(amap[k]["new"] == "confirm" and not eq(amap[k]) for k in ks),
                "confirm_err_q_b": sum(bmap[k]["new"] == "confirm" and not eq(bmap[k]) for k in ks),
                "retry_a": sum(amap[k]["new"] == "retry" for k in ks),
                "retry_b": sum(bmap[k]["new"] == "retry" for k in ks)}
    pairs = [(("F20_raw", 0), ("F5adapt", 400)),
             (("F5adapt", 400), ("F20adapt", 400)),
             (("F20_raw", 0), ("F20adapt", 400))]
    for a, b in pairs:
        nm = f"{a[0]}_s{a[1]}__to__{b[0]}_s{b[1]}"
        t = {"all_target": trans([x for x in rows if x["group"] == x["fold"]], a, b),
             "regression_all": trans([x for x in rows if x["group"] != x["fold"]], a, b),
             "by_fold_target": {sp: trans([x for x in rows if x["fold"] == sp and x["group"] == sp], a, b)
                                for sp in FOLDS}}
        for s in ("user_orig", "user_para", "oos50", "public100"):
            t[s] = trans([x for x in rows if x["group"] == s], a, b)
        out["paired"][nm] = t
    for st in (50, 100, 200, 400):
        a, b = ("F20_raw", 0), ("F20adapt", st)
        t = {"all_target": trans([x for x in rows if x["group"] == x["fold"]], a, b),
             "regression_all": trans([x for x in rows if x["group"] != x["fold"]], a, b),
             "by_fold_target": {sp: trans([x for x in rows if x["fold"] == sp and x["group"] == sp], a, b)
                                for sp in FOLDS}}
        for s in ("user_orig", "user_para", "oos50", "public100"):
            t[s] = trans([x for x in rows if x["group"] == s], a, b)
        out["paired"][f"F20_raw_s0__to__F20adapt_s{st}"] = t
    # single vs per-fold weight diagnostics
    def reg_items(model, step):
        per = defaultdict(dict)
        for x in rows:
            if x["model"] == model and int(x["step"]) == int(step) and x["group"] != x["fold"]:
                per[(x["group"], x["id"], x["pcm"])][x["fold"]] = x["cand1"]
        return per
    raw = reg_items("F20_raw", 0)
    out["single_vs_perfold_weights"] = {
        "F20_raw": {"single_weight": True, "state_sha256": C.F20000_STATE_SHA,
                    "shared_regression_items": len(raw),
                    "top1_folds_disagree": sum(1 for v in raw.values() if len(set(v.values())) > 1),
                    "note": "one public weight applied to all four folds"},
        "per_fold_models": {},
        "note": "F5adapt and F20adapt are four different leave-one-speaker-out weights, not one publishable weight",
    }
    for mname, step in (("F5adapt", 400), ("F20adapt", 400)):
        per = reg_items(mname, step)
        out["single_vs_perfold_weights"]["per_fold_models"][f"{mname}_s{step}"] = {
            "shared_regression_items": len(per),
            "top1_folds_disagree": sum(1 for v in per.values() if len(set(v.values())) > 1)}
    out["wall_s"] = round(time.time() - t0, 2)
    out["peak_working_set_mb_eval"] = C.C33.peak_working_set_mb()
    out["all_ok"] = three_way["mismatches"] == 0 and len(rows) == 1656 * 6
    (HERE / f"{args.prefix}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                             encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "rows": len(rows), "three_way": three_way,
                      "target_equiv": {k: out["results"][k]["metrics"]["target_all"]["equiv"]
                                       for k in out["results"]},
                      "target_exact": {k: out["results"][k]["metrics"]["target_all"]["exact"]
                                       for k in out["results"]},
                      "reg_equiv": {k: out["results"][k]["metrics"]["regression_all"]["equiv"]
                                    for k in out["results"]},
                      "paired": {k: {q: out["paired"][k]["all_target"][q] for q in
                                     ("equiv_a", "equiv_b", "equiv_gain", "equiv_loss")}
                                 for k in out["paired"] if "s400" in k or "s0__to__F20adapt_s0" in k}},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
