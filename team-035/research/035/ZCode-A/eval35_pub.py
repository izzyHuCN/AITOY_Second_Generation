"""035 ZCode-A · supplemental fixed-ratio public replay experiment evaluation.
Evaluates F20P (parent F20000 + unchanged 21 task slots + 2 public33 replay slots)
at step 400 on four folds (414 each), compares with main EVAL35 F20 raw / F20adapt400.
"""
import copy
import csv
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
EM_PAIRS_STRICT = {("EM-01", "EM-06"), ("EM-06", "EM-01")}
EM_PAIRS_EXT = {("EM-01", "EM-06"), ("EM-06", "EM-01"),
                ("EM-02", "EM-11"), ("EM-11", "EM-02"),
                ("EM-05", "EM-12"), ("EM-12", "EM-05")}


def main():
    torch.set_num_threads(1)
    t0 = time.time()
    coarse = C.U32.load_coarse()
    cfg0 = C.CORE.cfg
    wide = copy.deepcopy(cfg0); wide["trim"]["abs_floor_rms"] = 0.005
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
        items_by_fold[sp] = its
    rows = []
    three_way = {"checked": 0, "mismatches": 0}
    weights = {}
    for sp in FOLDS:
        pck = HERE / "runs" / f"F20P_{sp}_1401_s400.pt"
        model = C.build_narrow()
        ck = C.load_checkpoint(pck, model)
        weights[f"F20P_{sp}_s400"] = {"path": str(pck), "file_sha256": C.sha_file(pck),
                                      "weight_sha256": ck.get("weight_sha256"),
                                      "bytes": pck.stat().st_size, "steps": ck.get("steps"),
                                      "params": ck.get("params")}
        for it in items_by_fold[sp]:
            feat, peak04, peak, trigger = C.feature_for(it["pcm"], cfg0, wide, P7)
            with torch.no_grad():
                logits = model(feat.transpose(0, 1).unsqueeze(0))[0]
                lp = logits.log_softmax(-1)
            Tin = int(feat.shape[0]); Tlog = int(lp.shape[0])
            if not (Tlog == model.conv_len(Tin) == C.T22.conv_len(Tin) == (Tin + 1) // 2):
                raise SystemExit("length mismatch")
            three_way["checked"] += 1
            keep = coarse(lp.numpy())[:32]
            p = C.U32.score_lp32(lp, it, keep)
            ls = C.C33.letter_stats(logits.detach().unsqueeze(0), [Tlog])
            ref_int = it.get("_ref_intent")
            pred_int = vintent.get(p["cand1"])
            rows.append({
                "fold": sp, "group": it["set"], "id": it["id"], "pcm": it["pcm_sha256"],
                "model": "F20P", "step": 400,
                "topic": it["_topic"], "followup": it["_followup"], "word_risk": it["_word_risk"],
                "ref_intent": ref_int, "pred_intent": pred_int,
                "emotion_rev_strict": int(ref_int in ("EM-01", "EM-06") and (ref_int, pred_int) in EM_PAIRS_STRICT),
                "emotion_rev_ext": int(bool(ref_int and pred_int and (ref_int, pred_int) in EM_PAIRS_EXT)),

                "peak04": int(peak04), "peak": round(float(peak), 6), "trigger": int(trigger),
                "Tin": Tin, "Tlog": Tlog,
                "cand1": p["cand1"], "cand2": p["cand2"], "cand3": p["cand3"],
                "new": p["new"], "exact": p["exact"], "equiv": p["equiv"], "top3": p["top3"],
                "letter_frames": ls["frames"], "letter_letters": ls["letter_frames"],
                "letter_nonblank": ls["nonblank_frames"], "letter_space": ls["space_frames"],
                "utts_with_letter": 1 if ls["utts_with_letter"] > 0 else 0,
            })
        print(json.dumps({"done": f"F20P {sp} s400"}, ensure_ascii=False), flush=True)
    # load main EVAL35 rows for comparison
    comp_rows = []
    for r in csv.DictReader((HERE / "EVAL35_ROWS.csv").open(encoding="utf-8-sig")):
        if (r["model"] == "F20_raw" and r["step"] == "0") or (r["model"] == "F20adapt" and r["step"] == "400"):
            rr = dict(r)
            for k in ("step", "Tlog", "Tin", "letter_frames", "letter_letters", "letter_nonblank",
                      "letter_space", "utts_with_letter", "emotion_rev_strict", "emotion_rev_ext", "peak04"):
                rr[k] = int(r[k])
            comp_rows.append(rr)
    all_rows = comp_rows + rows
    cols = list(rows[0].keys())
    with (HERE / "PUBREPLAY_035_ROWS.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader(); w.writerows(rows)
    out = {"task": "035 ZCode-A", "kind": "pubreplay_035",
           "note": "supplemental after main: F20000 + unchanged 21 task slots + 2 public33 replay slots/step",
           "three_way_asserts": three_way, "weights": weights,
           "rows_f20p": len(rows), "rows_total_compare": len(all_rows),
           "summary": {}, "paired": {}}
    states = [("F20_raw", 0), ("F20adapt", 400), ("F20P", 400)]
    for m, st in states:
        base = [x for x in all_rows if x["model"] == m and int(x["step"]) == st]
        key = f"{m}_s{st}"
        tgt = [x for x in base if x["group"] == x["fold"]]
        reg = [x for x in base if x["group"] != x["fold"]]
        s = {"target_all": C.metrics(tgt), "regression_all": C.metrics(reg),
             "per_fold": {}, "per_set": {}}
        for sp in FOLDS:
            s["per_fold"][sp] = {
                "target": C.metrics([x for x in base if x["fold"] == sp and x["group"] == sp]),
                "regression": C.metrics([x for x in base if x["fold"] == sp and x["group"] != sp])}
        for st_name in ("user_orig", "user_para", "oos50", "public100"):
            s["per_set"][st_name] = C.metrics([x for x in base if x["group"] == st_name])
        em_rows = [x for x in tgt if x["ref_intent"] in ("EM-01", "EM-06")]
        em_ext = [x for x in tgt if x["ref_intent"] and x["ref_intent"].startswith("EM-")]
        s["emotion_reversal"] = {
            "strict_reversals": sum(x["emotion_rev_strict"] for x in em_rows),
            "strict_reversals_confirmed": sum(x["emotion_rev_strict"] and x["new"] == "confirm" for x in em_rows),
            "extended_reversals": sum(x["emotion_rev_ext"] for x in em_ext),
            "extended_reversals_confirmed": sum(x["emotion_rev_ext"] and x["new"] == "confirm" for x in em_ext),
        }
        s["weak_target"] = C.metrics([x for x in tgt if x["peak04"] == 1])
        out["summary"][key] = s

    def trans(sub, a, b):
        def keyf(x, ms):
            return x["model"] == ms[0] and int(x["step"]) == int(ms[1])
        amap = {(x["fold"], x["group"], x["id"], x["pcm"]): x for x in sub if keyf(x, a)}
        bmap = {(x["fold"], x["group"], x["id"], x["pcm"]): x for x in sub if keyf(x, b)}
        if set(amap) != set(bmap):
            raise SystemExit(f"paired keys mismatch {a} {b}")
        eq = lambda x: int(str(x["equiv"]) == "1")
        ks = list(amap)
        return {"n": len(ks), "equiv_a": sum(eq(amap[k]) for k in ks),
                "equiv_b": sum(eq(bmap[k]) for k in ks),
                "equiv_gain": sum(eq(bmap[k]) and not eq(amap[k]) for k in ks),
                "equiv_loss": sum(eq(amap[k]) and not eq(bmap[k]) for k in ks),
                "confirm_ok_a": sum(amap[k]["new"] == "confirm" and eq(amap[k]) for k in ks),
                "confirm_ok_b": sum(bmap[k]["new"] == "confirm" and eq(bmap[k]) for k in ks),
                "confirm_err_q_a": sum(amap[k]["new"] == "confirm" and not eq(amap[k]) for k in ks),
                "confirm_err_q_b": sum(bmap[k]["new"] == "confirm" and not eq(bmap[k]) for k in ks),
                "retry_a": sum(amap[k]["new"] == "retry" for k in ks),
                "retry_b": sum(bmap[k]["new"] == "retry" for k in ks)}
    for a, b in ((("F20_raw", 0), ("F20P", 400)), (("F20adapt", 400), ("F20P", 400))):
        nm = f"{a[0]}_s{a[1]}__to__{b[0]}_s{b[1]}"
        t = {"all_target": trans([x for x in all_rows if x["group"] == x["fold"]], a, b),
             "regression_all": trans([x for x in all_rows if x["group"] != x["fold"]], a, b),
             "by_fold_target": {sp: trans([x for x in all_rows if x["fold"] == sp and x["group"] == sp], a, b)
                                for sp in FOLDS}}
        for sn in ("user_orig", "user_para", "oos50", "public100"):
            t[sn] = trans([x for x in all_rows if x["group"] == sn], a, b)
        out["paired"][nm] = t
    tr = {}
    for sp in FOLDS:
        p = HERE / f"TRAIN35PUB_F20P_{sp}_1401.json"
        if p.exists():
            s = json.loads(p.read_text(encoding="utf-8"))
            tr[sp] = {k: s[k] for k in ("run_id", "wall_s", "loss_first", "loss_last", "frames_total",
                                        "frames_by_source_total", "trainable_items_total",
                                        "skipped_items_total", "total_slots", "public_schedule",
                                        "three_way_asserts", "weight_sha256_final")}
        else:
            tr[sp] = None
    out["train"] = tr
    out["all_ok"] = (three_way["mismatches"] == 0 and len(rows) == 1656 and
                     all(x is not None for x in tr.values()))
    out["wall_s"] = round(time.time() - t0, 2)
    (HERE / "PUBREPLAY_035.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                             encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "rows": len(rows),
                      "summary": {k: {"target_equiv": v["target_all"]["equiv"],
                                      "target_exact": v["target_all"]["exact"],
                                      "reg_equiv": v["regression_all"]["equiv"],
                                      "reg_confirm_err_q": v["regression_all"]["confirm_err_q"]}
                                  for k, v in out["summary"].items()},
                      "paired": {k: {q: out["paired"][k]["all_target"][q] for q in
                                     ("equiv_a", "equiv_b", "equiv_gain", "equiv_loss")}
                                 for k in out["paired"]}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
