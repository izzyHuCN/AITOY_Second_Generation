"""022 ZCode-A · leave-one-speaker-out evaluation.

For one model checkpoint and one target speaker (whose 200 original candidate
recordings were NOT in that fold's training):
  * frozen P7 (0.02) + full 1,000-sentence CTC scoring;
  * outputs exact V, same intent+answer, top3, top2 candidates, margin, spf, free
    decode, Q/core.py regret, old/new decisioning and negation contrast gap;
  * for weak-protection triggers, also re-scores under the peak04 rule (original
    trigger AND max 20 ms frame RMS < 0.04; uses abs floor 0.005);
  * writes rows with PCM sha and puts the truth columns last;
  * H-A QC strata (PASS/REVIEW/FAIL) recorded per item for separate summaries.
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
import torch.nn.functional as F

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
Q = D / "021_总控验收"
C = D / "020" / "Codex"
for _p in (str(Q),):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import core  # noqa: E402
import ctcscore  # noqa: E402
for _p in (str(D / "019_总控验收"),):
    if _p not in sys.path:
        sys.path.insert(0, _p)
from weak_guard import recommend  # noqa: E402

SRC = Path("<USER_HOME>/Documents/xwechat_files/[removed]/msg/file/2026-12")
ZIP = {"S01": zipfile.ZipFile(SRC / "33f6e39befa9-5-S01.zip")}
OUTER = zipfile.ZipFile(SRC / "录音.zip")
for sp, m in (("S02", "录音/02/33f6e39befa9-5-S02.zip"), ("S03", "录音/03/33f6e39befa9-5-S03.zip")):
    ZIP[sp] = zipfile.ZipFile(io.BytesIO(OUTER.read(m)))


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def read_pcm(sp, fn):
    raw = ZIP[sp].read(fn)
    with wave.open(io.BytesIO(raw)) as w:
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").copy()
    return raw, pcm


def score_lp(lp, task_id):
    """Same maths as Q/core.py score_one, plus top3 and free decode."""
    raw = ctcscore.batch_scores(lp, core.lib, "cpu")[0]
    score = raw / core.lens
    order = np.argsort(score)[::-1]
    i, j = int(order[0]), int(order[1])
    t, u = core.lookup[core.lib[i]], core.lookup[core.lib[j]]
    margin = float(score[i] - score[j])
    spf = float(raw[i]) / len(lp)
    ids = lp.argmax(-1).unique_consecutive()
    ids = ids[ids != 0]
    greedy = ctcscore.greedy(lp)
    # CTC loss of the free greedy path, exactly as Q/core.py
    if len(ids):
        free = -float(F.ctc_loss(lp[:, None, :], ids, torch.tensor([len(lp)]),
                                 torch.tensor([len(ids)]), reduction="sum"))
    else:
        free = -float(F.ctc_loss(lp[:, None, :], torch.tensor([0]), torch.tensor([len(lp)]),
                                 torch.tensor([1]), reduction="sum"))
    regret = (free - float(raw[i])) / core.lens[i]
    base = int(margin >= 0.50 and spf >= -1.1)
    tag, new, gap = core.action(lp, t, u, margin, spf, regret, float(score[i]))
    truth = core.v[task_id]
    def same(tid):
        x = core.v[tid]
        return x["意图"] == truth["意图"] and x["英文回答"].strip() == truth["英文回答"].strip()
    top3 = any(same(core.lookup[core.lib[int(k)]]) for k in order[:3])
    return {"cand1": t, "cand2": u, "margin": round(margin, 4), "spf": round(spf, 4),
            "free_decode": greedy, "regret": round(regret, 4), "base_gate": base,
            "old": tag, "new": new, "neg_gap": None if gap is None else round(float(gap), 4),
            "exact": int(t == task_id), "equiv": int(same(t)), "top3": int(top3)}


def forward(model, feat):
    with torch.no_grad():
        return model(feat.transpose(0, 1).unsqueeze(0))[0].log_softmax(-1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--speaker", required=True, choices=("S01", "S02", "S03"))
    ap.add_argument("--step", type=int, default=400)
    args = ap.parse_args()
    torch.set_num_threads(1)

    cand = csvrows(D / "018_录音预审" / "train_candidate.csv")
    items = [r for r in cand if r["speaker"] == args.speaker]
    assert len(items) == 200
    qc = {r["id"]: r for r in csvrows(D / "018" / "Harness-A" / "qc.csv")
          if r["speaker"] == args.speaker}
    vindex = {r["v_id"]: r for r in
              (json.loads(l) for l in (D / "harness-desktop-005" / "corpus" / "v_index.jsonl")
               .read_text(encoding="utf-8").splitlines() if l.strip())}
    model, ck = core.P7.load_ctc(args.ckpt, "cpu")
    model.eval()
    cfg = core.cfg
    if cfg.get("param_hash") != "06ba6c1b4ce7c054":
        raise SystemExit(f"unexpected pipeline {cfg.get('param_hash')}")
    wide = copy.deepcopy(cfg)
    wide["trim"]["abs_floor_rms"] = 0.005

    rows, wide_rows = [], []
    for r in items:
        raw, pcm = read_pcm(args.speaker, r["file"])
        if hashlib.sha256(raw).hexdigest() != r["sha256"]:
            raise SystemExit(f"file sha mismatch {r['id']}")
        if hashlib.sha256(pcm.tobytes()).hexdigest() != r["pcm_sha256"]:
            raise SystemExit(f"pcm sha mismatch {r['id']}")
        feat = core.P7.process(pcm, cfg)["feat"]
        lp = forward(model, feat)
        pred = score_lp(lp, r["id"])
        _, info = recommend(pcm, cfg, core.P7)
        trigger = bool(info.get("trigger"))
        peak = float(info.get("peak", 0.0))
        peak04 = trigger and peak < 0.04
        base = {"model": args.model, "speaker": args.speaker, "id": r["id"],
                "pcm_sha256": r["pcm_sha256"], "step": args.step, "kind": "orig",
                **pred, "trigger": int(trigger), "peak": round(peak, 5),
                "p20": round(float(info.get("p20", 0.0)), 6),
                "base_frames": info.get("base"), "wide_frames": info.get("wide"),
                "peak04": int(peak04)}
        ref = vindex.get(r["id"], {}) or {}
        base.update({"ref_v": r["id"], "ref_text": ref.get("text"), "ref_intent": ref.get("intent"),
                     "ref_answer": ref.get("answer"),
                     "qc_decision": (qc.get(r["id"]) or {}).get("decision"),
                     "qc_reasons": (qc.get(r["id"]) or {}).get("reasons")})
        rows.append(base)
        if peak04:
            feat_w = core.P7.process(pcm, wide)["feat"]
            lp_w = forward(model, feat_w)
            pred_w = score_lp(lp_w, r["id"])
            wrow = {**base, **pred_w, "kind": "peak04_wide"}
            wide_rows.append(wrow)
    cols = list(rows[0].keys())
    tag = args.model
    with (HERE / f"EVAL22_{tag}.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader(); w.writerows(rows); w.writerows(wide_rows)

    def agg(xs):
        return {"n": len(xs), "exact": sum(x["exact"] for x in xs),
                "equiv": sum(x["equiv"] for x in xs), "top3": sum(x["top3"] for x in xs),
                "triggers": sum(x["trigger"] for x in xs),
                "peak04": sum(x["peak04"] for x in xs),
                "new": dict(Counter(x["new"] for x in xs)),
                "old": dict(Counter(x["old"] for x in xs))}

    out = {"tag": tag, "speaker": args.speaker, "step": args.step,
           "ckpt": args.ckpt, "weight_sha256": ck.get("weight_sha256"),
           "all": agg(rows),
           "strata": {}, "peak04_wide": agg(wide_rows) if wide_rows else None}
    for dec in ("PASS", "REVIEW", "FAIL"):
        xs = [x for x in rows if x["qc_decision"] == dec]
        if xs:
            out["strata"][dec] = agg(xs)
    xs = [x for x in rows if x["trigger"]]
    if xs:
        out["trigger"] = agg(xs)
    xs = [x for x in rows if x["peak04"]]
    if xs:
        out["peak04_orig"] = agg(xs)
    (HERE / f"EVAL22_{tag}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                             encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("tag", "speaker", "step", "all") if k in out}, ensure_ascii=False))


if __name__ == "__main__":
    main()
