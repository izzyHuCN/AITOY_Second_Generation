"""033 ZCode-A · K32 evaluation of wide33 vs narrow 032 C on S02/S04 folds,
checkpoints 100/200/400, heldout target 200 and locked regression 214 per fold.

Same chosen preprocessing feature, same 027/fast.dll K32 coarse top-32, same exact
FP32 top-32 rescore and action chain as 032 UNIFIED032. Truth is used only after
prediction for scoring; feature extraction and model input are PCM-only.
"""
import copy
import csv
import hashlib
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common33 as C  # noqa: E402
import unified032 as U32  # noqa: E402

FOLDS = ("S02", "S04")
STEPS = (100, 200, 400)
MODELS = ("narrow32C", "wide33")


def jl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8-sig").splitlines() if l.strip()]


def read_csv(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def feature_for(pcm, cfg0, wide, P7):
    _, info = U32.E23.recommend(pcm, cfg0, P7)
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
    return feat, peak04


def load_model(kind, sp, step):
    if kind == "wide33":
        p = HERE / "runs" / f"W_{sp}_1401_s{step}.pt"
        model = C.build_wide()
    else:
        p = U32.D / "032" / "ZCode-A" / "runs" / f"C_{sp}_1401_s{step}.pt"
        model = C.build_narrow()
    ck = torch.load(str(p), map_location="cpu", weights_only=True)
    model.load_state_dict(ck["model"], strict=True)
    model.eval()
    wsha = C.weight_sha(model)
    if ck.get("weight_sha256") != wsha:
        raise SystemExit(f"weight sha mismatch {p}")
    return model, {"path": str(p), "file_sha256": C.sha_file(p), "weight_sha256": wsha,
                   "bytes": p.stat().st_size, "cfg": model.config(), "strides": ck.get("strides")}


def score_one(model, feat, it):
    with torch.no_grad():
        logits = model(feat.transpose(0, 1).unsqueeze(0))[0]
        lp = logits.log_softmax(-1)
    Tin = int(feat.shape[0])
    Tlog = int(lp.shape[0])
    Lm = int(model.conv_len(Tin))
    Lr = int(C.T22.conv_len(Tin))
    if not (Tlog == Lm == Lr == (Tin + 1) // 2):
        raise SystemExit(f"three-way length mismatch Tin={Tin} Tlog={Tlog} model={Lm} ref={Lr}")
    keep = COARSE(lp.numpy())[:32]
    p = U32.score_lp32(lp, it, keep)
    ls = C.letter_stats(logits.detach().unsqueeze(0), [Tlog])
    p["letter"] = ls
    p["Tin"] = Tin
    p["Tlog"] = Tlog
    return p


def metrics(rows):
    def eq(v):
        return str(v) == "1"
    actions = Counter(str(x["new"]) for x in rows)
    frames = sum(x["Tlog"] for x in rows)
    letters = sum(x["letter_letters"] for x in rows)
    nonblank = sum(x["letter_nonblank"] for x in rows)
    space = sum(x["letter_space"] for x in rows)
    utt_letter = sum(x["utts_with_letter"] for x in rows)
    return {
        "n": len(rows), "exact": sum(eq(x["exact"]) for x in rows),
        "equiv": sum(eq(x["equiv"]) for x in rows), "top3": sum(eq(x["top3"]) for x in rows),
        "confirm": actions.get("confirm", 0),
        "confirm_ok": sum(x["new"] == "confirm" and eq(x["equiv"]) for x in rows),
        "confirm_err": sum(x["new"] == "confirm" and str(x["equiv"]) == "0" for x in rows),
        "confirm_err_q": sum(x["new"] == "confirm" and not eq(x["equiv"]) for x in rows),
        "actions": dict(sorted(actions.items())),
        "update_or_reject_count": actions.get("retry", 0),
        "check_count": actions.get("neutral_check", 0),
        "letter": {"frames": frames, "letters": letters, "nonblank": nonblank, "space": space,
                   "letter_frame_rate": round(letters / frames, 6) if frames else 0.0,
                   "nonblank_frame_rate": round(nonblank / frames, 6) if frames else 0.0,
                   "space_frame_rate": round(space / frames, 6) if frames else 0.0,
                   "utt_with_letter_rate": round(utt_letter / len(rows), 6) if rows else 0.0},
    }


COARSE = None


def main():
    global COARSE
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--folds", default="S02,S04")
    ap.add_argument("--prefix", default="EVAL33")
    args = ap.parse_args()
    folds = tuple(x.strip() for x in args.folds.split(",") if x.strip())
    torch.set_num_threads(1)
    t0 = time.time()
    COARSE = U32.load_coarse()
    cfg0 = U32.core.cfg
    if cfg0["trim"]["abs_floor_rms"] != 0.02:
        raise SystemExit("unexpected cfg0")
    wide_cfg = copy.deepcopy(cfg0)
    wide_cfg["trim"]["abs_floor_rms"] = 0.005
    P7 = U32.core.P7
    vindex = {r["v_id"]: r for r in jl(U32.D / "harness-desktop-005" / "corpus" / "v_index.jsonl")}
    risk_words = set()
    for r in read_csv(U32.D / "031_总控验收" / "no_tail.csv"):
        if r["qc_notes"].startswith("high_risk_word"):
            for w in r["qc_notes"].split(":", 1)[1].split(","):
                w = re.sub(r"[^a-z]", "", w.lower())
                if w:
                    risk_words.add(w)
    items = {}
    for sp in folds:
        items[sp] = U32.E27.human_items(sp) + U32.E24._sets_regression()
        for it in items[sp]:
            tid = it.get("ref_v")
            vi = vindex.get(tid, {}) if tid else {}
            text = (it.get("text") or vi.get("text") or it.get("answer") or "")
            toks = set(re.findall(r"[a-z]+", text.lower()))
            it["_topic"] = vi.get("topic", "")
            it["_followup"] = vi.get("followup")
            it["_word_risk"] = int(bool(toks & risk_words)) if (it["set"] == sp or tid) else None
    rows = []
    weights = {}
    three_way = {"checked": 0, "mismatches": 0}
    for sp in folds:
        for kind in MODELS:
            for step in STEPS:
                model, winfo = load_model(kind, sp, step)
                weights[f"{kind}_{sp}_s{step}"] = winfo
                for it in items[sp]:
                    feat, peak04 = feature_for(it["pcm"], cfg0, wide_cfg, P7)
                    p = score_one(model, feat, it)
                    three_way["checked"] += 1
                    row = {
                        "fold": sp, "group": it["set"], "id": it["id"], "pcm": it["pcm_sha256"],
                        "model": kind, "step": step,
                        "topic": it["_topic"], "followup": it["_followup"],
                        "word_risk": it["_word_risk"], "peak04": int(peak04),
                        "Tin": p["Tin"], "Tlog": p["Tlog"],
                        "cand1": p["cand1"], "cand2": p["cand2"], "cand3": p["cand3"],
                        "new": p["new"], "exact": p["exact"], "equiv": p["equiv"], "top3": p["top3"],
                        "letter_frames": p["letter"]["frames"],
                        "letter_letters": p["letter"]["letter_frames"],
                        "letter_nonblank": p["letter"]["nonblank_frames"],
                        "letter_space": p["letter"]["space_frames"],
                        "utts_with_letter": 1 if p["letter"]["utts_with_letter"] > 0 else 0,
                    }
                    rows.append(row)
                print(json.dumps({"fold": sp, "model": kind, "step": step, "done": len(items[sp])},
                                 ensure_ascii=False), flush=True)
    cols = list(rows[0].keys())
    with (HERE / f"{args.prefix}_ROWS.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader(); w.writerows(rows)
    # aggregations
    out = {"task": "033 ZCode-A", "kind": "eval33_wide_vs_032C", "folds": list(folds),
           "steps": list(STEPS), "models": list(MODELS), "weights": weights,
           "three_way_asserts": three_way, "rows": len(rows),
           "regression_sets_used_for_training_or_tuning": False,
           "metrics": {}, "per_fold": {}, "per_set": {}, "target_strata": {}}
    for kind in MODELS:
        for step in STEPS:
            base = [x for x in rows if x["model"] == kind and x["step"] == step]
            tgt = [x for x in base if x["group"] == x["fold"]]
            reg = [x for x in base if x["group"] != x["fold"]]
            out["metrics"][f"{kind}_s{step}"] = {
                "target_4fold": metrics(tgt), "regression_all": metrics(reg)}
            for sp in folds:
                out["per_fold"][f"{kind}_{sp}_s{step}"] = {
                    "target": metrics([x for x in base if x["fold"] == sp and x["group"] == sp]),
                    "regression": metrics([x for x in base if x["fold"] == sp and x["group"] != sp])}
                for s in ("user_orig", "user_para", "oos50", "public100"):
                    out["per_set"][f"{kind}_{sp}_s{step}_{s}"] = metrics(
                        [x for x in base if x["fold"] == sp and x["group"] == s])
            # target strata aggregated over S02+S04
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
                strata[key] = metrics([x for x in tgt if fn(x)])
            out["target_strata"][f"{kind}_s{step}"] = strata
            reg_sets = {s: metrics([x for x in reg if x["group"] == s])
                        for s in ("user_orig", "user_para", "oos50", "public100")}
            out["per_set"][f"{kind}_s{step}_4fold_sets"] = reg_sets
    # paired wide vs narrow per step target and regression sets
    out["paired_wide_vs_narrow"] = {}
    for step in STEPS:
        wrows = {(x["fold"], x["group"], x["id"]): x for x in rows
                 if x["model"] == "wide33" and x["step"] == step}
        nrows = {(x["fold"], x["group"], x["id"]): x for x in rows
                 if x["model"] == "narrow32C" and x["step"] == step}
        if set(wrows) != set(nrows):
            raise SystemExit("paired keys mismatch")
        for scope in ("target", "regression_all", "user_orig", "user_para", "oos50", "public100"):
            keys = [k for k in wrows if (scope == "target" and wrows[k]["group"] == k[0]) or
                    (scope == "regression_all" and wrows[k]["group"] != k[0]) or
                    (scope == wrows[k]["group"])]
            eq = lambda x: int(str(x["equiv"]) == "1")
            out["paired_wide_vs_narrow"][f"s{step}_{scope}"] = {
                "n": len(keys),
                "narrow_equiv": sum(eq(nrows[k]) for k in keys),
                "wide_equiv": sum(eq(wrows[k]) for k in keys),
                "equiv_gain": sum(eq(wrows[k]) and not eq(nrows[k]) for k in keys),
                "equiv_loss": sum(eq(nrows[k]) and not eq(wrows[k]) for k in keys),
                "narrow_exact": sum(int(str(nrows[k]["exact"]) == "1") for k in keys),
                "wide_exact": sum(int(str(wrows[k]["exact"]) == "1") for k in keys),
                "narrow_confirm_ok": sum(nrows[k]["new"] == "confirm" and eq(nrows[k]) for k in keys),
                "wide_confirm_ok": sum(wrows[k]["new"] == "confirm" and eq(wrows[k]) for k in keys),
                "narrow_confirm_err_q": sum(nrows[k]["new"] == "confirm" and not eq(nrows[k]) for k in keys),
                "wide_confirm_err_q": sum(wrows[k]["new"] == "confirm" and not eq(wrows[k]) for k in keys),
            }
    out["wall_s"] = round(time.time() - t0, 2)
    out["peak_working_set_mb_eval"] = C.peak_working_set_mb()
    out["all_ok"] = three_way["mismatches"] == 0 and len(rows) == len(folds) * len(STEPS) * len(MODELS) * 414
    (HERE / f"{args.prefix}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                      encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "rows": len(rows),
                      "three_way": three_way,
                      "totals": {k: {q: out["metrics"][k]["target_4fold"][q]
                                     for q in ("n", "exact", "equiv", "top3", "confirm", "confirm_ok", "confirm_err_q")}
                                 for k in out["metrics"]},
                      "reg": {k: {q: out["metrics"][k]["regression_all"][q]
                                  for q in ("equiv", "confirm", "confirm_ok", "confirm_err_q")}
                              for k in out["metrics"]}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
