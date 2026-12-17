"""023 ZCode-A · unified FP32 evaluation for 022/023 models.

Sets:
  human S01/S02/S03  200 candidate recordings of that speaker (all kept)
  s04                200 dev recordings (S04)
  user_orig 23, user_para 41, oos50 (regression)

Per item: exact V, same intent+answer, top3, top1-3 ids and unrounded scores,
margin, spf, free decode, Q/core.py regret / old / new / negation gap, PCM sha.
For weak-protection triggers, also writes a peak04_wide row (abs floor 0.005 when
original trigger AND max 20 ms frame RMS < 0.04).
Blank fix: empty greedy path uses CTC target length 0 (equal to the all-blank
log-prob, verified), not a length-1 blank target.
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
Q = D / "022_总控验收"
P21 = D / "021_总控验收"
A22 = D / "022" / "ZCode-A"
for _p in (str(P21),):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import core  # noqa: E402
import ctcscore  # noqa: E402
for _p in (str(Q),):
    if _p not in sys.path:
        sys.path.insert(0, _p)
for _p in (str(D / "019_总控验收"),):
    if _p not in sys.path:
        sys.path.insert(0, _p)
from weak_guard import recommend  # noqa: E402

SRC = Path("<USER_HOME>/Documents/xwechat_files/[removed]/msg/file/2026-12")
OUTER = zipfile.ZipFile(SRC / "录音.zip")
ZIP = {"S01": zipfile.ZipFile(SRC / "33f6e39befa9-5-S01.zip")}
for sp, m in (("S02", "录音/02/33f6e39befa9-5-S02.zip"), ("S03", "录音/03/33f6e39befa9-5-S03.zip"),
              ("S04", "录音/04/33f6e39befa9-5-S04.zip")):
    ZIP[sp] = zipfile.ZipFile(io.BytesIO(OUTER.read(m)))


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def jsonl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8-sig").splitlines() if l.strip()]


def read_pcm(sp, fn):
    raw = ZIP[sp].read(fn)
    with wave.open(io.BytesIO(raw)) as w:
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").copy()
    return raw, pcm


def score_lp(lp, task_id=None, ref_intent=None, ref_answer=None):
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
    # blank fix: empty target length 0 (equals the all-blank path sum)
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
           "score1": float(score[i]), "score2": float(score[j]),
           "score3": float(score[int(order[2])]),
           "margin": margin, "spf": spf, "free_decode": greedy,
           "regret": float(regret), "base_gate": base, "old": tag, "new": new,
           "neg_gap": None if gap is None else float(gap),
           "exact": "NA", "equiv": "NA", "top3": "NA"}
    if task_id is not None:
        truth = core.v[task_id]
        ri, ra = truth["意图"], truth["英文回答"].strip()
        def same(tid):
            x = core.v[tid]
            return x["意图"] == ri and x["英文回答"].strip() == ra
        rec["exact"] = int(t == task_id)
        rec["equiv"] = int(same(t))
        rec["top3"] = int(any(same(core.lookup[core.lib[int(k)]]) for k in order[:3]))
    elif ref_intent is not None and ref_answer is not None:
        ra = ref_answer.strip()
        def same(tid):
            x = core.v[tid]
            return x["意图"] == ref_intent and x["英文回答"].strip() == ra
        rec["equiv"] = int(same(t))
        rec["top3"] = int(any(same(core.lookup[core.lib[int(k)]]) for k in order[:3]))
    return rec


def forward(model, feat):
    with torch.no_grad():
        return model(feat.transpose(0, 1).unsqueeze(0))[0].log_softmax(-1)


def sets_human(sp):
    cand = csvrows(D / "018_录音预审" / "train_candidate.csv")
    qc = {r["id"]: r for r in csvrows(D / "018" / "Harness-A" / "qc.csv") if r["speaker"] == sp}
    out = []
    for r in cand:
        if r["speaker"] != sp:
            continue
        out.append({"id": r["id"], "speaker": sp, "file": r["file"], "sha256": r["sha256"],
                    "pcm_sha256": r["pcm_sha256"], "ref_v": r["id"],
                    "qc_decision": (qc.get(r["id"]) or {}).get("decision"),
                    "qc_reasons": (qc.get(r["id"]) or {}).get("reasons")})
    assert len(out) == 200
    return out


def sets_s04():
    rows = csvrows(D / "018_录音预审" / "dev.csv")
    assert len(rows) == 200
    return [{"id": r["id"], "speaker": "S04", "file": r["file"], "sha256": r["sha256"],
             "pcm_sha256": r["pcm_sha256"], "ref_v": r["id"],
             "qc_decision": "REVIEW" if r.get("check") else "PASS",
             "qc_reasons": r.get("check")} for r in rows]


def sets_regression():
    sys.path.insert(0, str(D / "019" / "ZCode-A"))
    import eval19 as E19
    u = E19.user_sets()
    out = []
    for name, items in (("user_orig", u["user_orig"]), ("user_para", u["user_para"])):
        for x in items:
            out.append({"id": x["id"], "speaker": "USER", "set": name,
                        "pcm": x["pcm"], "pcm_sha256": x["pcm_sha256"],
                        "ref_v": x.get("expected_v"), "intent": x["intent"],
                        "answer": x["answer"], "text": x["text"],
                        "qc_decision": None, "qc_reasons": None})
    import eval5
    for x in eval5.load_sets()["oos50"]:
        pcm = core.P7.read_wav(x["wav"]) if "wav" in x else x["pcm"]
        out.append({"id": x["id"], "speaker": "OOS", "set": "oos50", "pcm": pcm,
                    "pcm_sha256": x.get("pcm_sha256") or x.get("pcm"),
                    "ref_v": None, "intent": None, "answer": None, "text": x.get("text"),
                    "qc_decision": None, "qc_reasons": None})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--set", required=True, choices=("S01", "S02", "S03", "S04", "regression"))
    ap.add_argument("--step", type=int, required=True)
    args = ap.parse_args()
    torch.set_num_threads(1)
    if args.set == "S04":
        items = sets_s04()
    elif args.set == "regression":
        items = sets_regression()
    else:
        items = sets_human(args.set)
    vindex = {r["v_id"]: r for r in
              (json.loads(l) for l in (D / "harness-desktop-005" / "corpus" / "v_index.jsonl")
               .read_text(encoding="utf-8").splitlines() if l.strip())}
    model, ck = core.P7.load_ctc(args.ckpt, "cpu")
    model.eval()
    wide = copy.deepcopy(core.cfg)
    wide["trim"]["abs_floor_rms"] = 0.005

    rows = []
    for x in items:
        if "pcm" in x:
            pcm = x["pcm"]
        else:
            raw, pcm = read_pcm(x["speaker"], x["file"])
            if hashlib.sha256(raw).hexdigest() != x["sha256"]:
                raise SystemExit(f"file sha mismatch {x['id']}")
            if hashlib.sha256(pcm.tobytes()).hexdigest() != x["pcm_sha256"]:
                raise SystemExit(f"pcm sha mismatch {x['id']}")
        feat = core.P7.process(pcm, core.cfg)["feat"]
        if x["ref_v"]:
            pred = score_lp(forward(model, feat), x["ref_v"])
        elif x.get("intent") is not None and x.get("answer") is not None:
            pred = score_lp(forward(model, feat), None, x["intent"], x["answer"])
        else:
            pred = score_lp(forward(model, feat))
        _, info = recommend(pcm, core.cfg, core.P7)
        trigger = bool(info.get("trigger"))
        peak = float(info.get("peak", 0.0))
        peak04 = trigger and peak < 0.04
        ref = vindex.get(x["ref_v"], {}) if x["ref_v"] else {}
        base = {"model": args.model, "set": x.get("set", args.set), "speaker": x["speaker"],
                "id": x["id"], "pcm_sha256": x.get("pcm_sha256"), "step": args.step,
                "kind": "orig", **pred, "trigger": int(trigger), "peak": peak,
                "p20": float(info.get("p20", 0.0)), "base_frames": info.get("base"),
                "wide_frames": info.get("wide"), "peak04": int(peak04),
                "ref_v": x["ref_v"], "ref_text": ref.get("text") or x.get("text"),
                "ref_intent": ref.get("intent") or x.get("intent"),
                "ref_answer": ref.get("answer") or x.get("answer"),
                "qc_decision": x.get("qc_decision"), "qc_reasons": x.get("qc_reasons")}
        rows.append(base)
        if peak04:
            if x["ref_v"]:
                pred_w = score_lp(forward(model, core.P7.process(pcm, wide)["feat"]), x["ref_v"])
            elif x.get("intent") is not None and x.get("answer") is not None:
                pred_w = score_lp(forward(model, core.P7.process(pcm, wide)["feat"]), None,
                                  x["intent"], x["answer"])
            else:
                pred_w = score_lp(forward(model, core.P7.process(pcm, wide)["feat"]))
            rows.append({**base, **pred_w, "kind": "peak04_wide"})
    cols = list(rows[0].keys())
    with (HERE / f"EVAL23_{args.model}.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader(); w.writerows(rows)
    def agg(xs):
        return {"n": len(xs), "exact": sum(1 for z in xs if z["exact"] == 1),
                "equiv": sum(1 for z in xs if z["equiv"] == 1),
                "equiv_na": sum(1 for z in xs if z["equiv"] == "NA"),
                "top3": sum(1 for z in xs if z["top3"] == 1),
                "confirm": sum(1 for z in xs if z["new"] == "confirm"),
                "confirm_ok": sum(1 for z in xs if z["new"] == "confirm" and z["equiv"] == 1),
                "confirm_err": sum(1 for z in xs if z["new"] == "confirm" and z["equiv"] == 0),
                "triggers": sum(z["trigger"] for z in xs),
                "peak04": sum(z["peak04"] for z in xs)}
    out = {"task": "023 ZCode-A", "model": args.model, "set": args.set, "step": args.step,
           "ckpt": args.ckpt, "weight_sha256": ck.get("weight_sha256"),
           "orig": agg([z for z in rows if z["kind"] == "orig"]),
           "wide": agg([z for z in rows if z["kind"] == "peak04_wide"]),
           "strata": {}, "by_set": {}}
    for dec in ("PASS", "REVIEW", "FAIL"):
        xs = [z for z in rows if z["kind"] == "orig" and z["qc_decision"] == dec]
        if xs:
            out["strata"][dec] = agg(xs)
    for name in sorted({z["set"] for z in rows}):
        xs = [z for z in rows if z["kind"] == "orig" and z["set"] == name]
        out["by_set"][name] = agg(xs)
    (HERE / f"EVAL23_{args.model}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                                    encoding="utf-8")
    print(json.dumps({"model": args.model, "set": args.set, "orig": out["orig"],
                      "wide": out["wide"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
