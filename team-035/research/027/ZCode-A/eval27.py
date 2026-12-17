"""027 ZCode-A · evaluation with explicit chosen peak04 config.

chosen = wide(0.005) if tell_trigger AND max_frame_rms < 0.04 else cfg0(0.02).
All 1000-sentence CTC scoring in FP32; rows: orig (cfg0), peak04_wide (actual wide
run for peak04 items), chosen (the explicitly executed chosen configuration).
"""
import argparse
import copy
import csv
import hashlib
import io
import json
import sys
import wave
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
sys.path.insert(0, str(D / "024" / "ZCode-A"))
sys.path.insert(0, str(D / "023" / "ZCode-A"))
import eval24 as E24  # noqa: E402
E23 = E24.E
sys.path.insert(0, str(HERE))
import fold27 as F27  # noqa: E402


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def human_items(sp):
    rows = F27.csvrows(D / "018_录音预审" / ("dev.csv" if sp == "S04" else "train_candidate.csv"))
    out = []
    for r in rows:
        if r["speaker"] != sp:
            continue
        raw, pcm = F27.read_pcm(sp, r["file"])
        if hashlib.sha256(raw).hexdigest() != r["sha256"] or hashlib.sha256(pcm.tobytes()).hexdigest() != r["pcm_sha256"]:
            raise SystemExit(f"hash mismatch {r['id']}")
        out.append({"set": sp, "id": r["id"], "speaker": sp, "pcm": pcm,
                    "pcm_sha256": r["pcm_sha256"], "ref_v": r["id"], "intent": None,
                    "answer": None, "text": None})
    assert len(out) == 200
    return out


def forward(model, feat):
    with torch.no_grad():
        return model(feat.transpose(0, 1).unsqueeze(0))[0].log_softmax(-1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--set", required=True)
    ap.add_argument("--step", type=int, default=400)
    args = ap.parse_args()
    torch.set_num_threads(1)
    if args.set == "regression":
        items = E24._sets_regression()
    else:
        items = human_items(args.set)
    model, ck = E24.strict_load(args.ckpt, "cpu")
    model.eval()
    cfg0 = E23.core.cfg
    assert cfg0["trim"]["abs_floor_rms"] == 0.02
    wide = copy.deepcopy(cfg0)
    wide["trim"]["abs_floor_rms"] = 0.005
    P7 = E23.core.P7
    lib = E23.core.lib

    rows = []
    for x in items:
        pcm = x["pcm"]
        _, info = E23.recommend(pcm, cfg0, P7)
        trigger = bool(info.get("trigger"))
        peak = float(info.get("peak", 0.0))
        peak04 = trigger and peak < 0.04
        cfg_used = wide if peak04 else cfg0
        floor = 0.005 if peak04 else 0.02

        feat0 = P7.process(pcm, cfg0)["feat"]
        lp0 = forward(model, feat0)
        ctx = {k: x.get(k) for k in ("ref_v", "intent", "answer")}
        pred0 = E23.score_lp(lp0, ctx["ref_v"], ctx["intent"], ctx["answer"])
        if peak04:
            featw = P7.process(pcm, wide)["feat"]
            lpw = forward(model, featw)
            predw = E23.score_lp(lpw, ctx["ref_v"], ctx["intent"], ctx["answer"])
            predc = predw
        else:
            predw = None
            predc = pred0
        base = {"model": args.model, "set": x.get("set", args.set), "speaker": x.get("speaker"),
                "id": x["id"], "pcm_sha256": x.get("pcm_sha256"), "step": args.step,
                "model_weight_sha256": ck.get("weight_sha256"),
                "model_file_sha256": F27.sha_file(args.ckpt),
                "trigger": int(trigger), "peak": round(peak, 6),
                "p20": round(float(info.get("p20", 0.0)), 6), "peak04": int(peak04)}
        for kind, pred, floor_v in (("orig", pred0, 0.02),
                                    ("peak04_wide", predw, 0.005),
                                    ("chosen", predc, floor)):
            if pred is None:
                continue
            row = {**base, "kind": kind, "config_floor": floor_v}
            row.update({k: pred[k] for k in ("cand1", "cand2", "cand3", "score1", "score2", "score3",
                                             "margin", "spf", "free_decode", "regret", "base_gate",
                                             "old", "new", "neg_gap", "exact", "equiv", "top3")})
            ref = E23.core.v.get(x["ref_v"], {}) if x.get("ref_v") else {}
            row.update({"ref_v": x.get("ref_v"), "ref_text": ref.get("text") or x.get("text"),
                        "ref_intent": ref.get("intent") or x.get("intent"),
                        "ref_answer": ref.get("answer") or x.get("answer"),
                        "ref_context_text": None, "qc_decision": None, "qc_reasons": None})
            rows.append(row)
    cols = list(rows[0].keys())
    with (HERE / f"EVAL27_{args.model}.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    def agg(xs):
        return {"n": len(xs), "exact": sum(1 for z in xs if z["exact"] == 1),
                "equiv": sum(1 for z in xs if z["equiv"] == 1),
                "top3": sum(1 for z in xs if z["top3"] == 1),
                "confirm": sum(1 for z in xs if z["new"] == "confirm"),
                "confirm_ok": sum(1 for z in xs if z["new"] == "confirm" and z["equiv"] == 1),
                "confirm_err": sum(1 for z in xs if z["new"] == "confirm" and z["equiv"] == 0)}

    out = {"task": "027 ZCode-A", "model": args.model, "set": args.set, "step": args.step,
           "ckpt": args.ckpt, "weight_sha256": ck.get("weight_sha256"),
           "policy": "chosen = wide(0.005) if trigger and peak<0.04 else cfg0(0.02); actual wide tensor computed",
           "kinds": {}, "by_set": {}}
    for kind in ("orig", "peak04_wide", "chosen"):
        xs = [z for z in rows if z["kind"] == kind]
        if xs:
            out["kinds"][kind] = agg(xs)
    for name in sorted({z["set"] for z in rows}):
        xs = [z for z in rows if z["kind"] == "chosen" and z["set"] == name]
        out["by_set"][name] = agg(xs)
    (HERE / f"EVAL27_{args.model}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                                    encoding="utf-8")
    print(json.dumps({"model": args.model, "set": args.set,
                      "chosen": out["kinds"].get("chosen"),
                      "orig": out["kinds"].get("orig")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
