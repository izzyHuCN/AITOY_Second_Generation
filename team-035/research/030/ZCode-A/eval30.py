"""030 ZCode-A · evaluation of trained X1 checkpoints.

Chosen config executed per item: wide(0.005) iff recommend trigger and peak<0.04,
else cfg0(0.02). Full 1000-sentence FP32 CTC; outputs exact ID, same-answer
(equiv), top3, missing-top3/top32 (equiv rank), correct/wrong confirmations,
and per-item scores for paired comparisons. Sets:
  dev98      internal user development split (BATCH_009_V2 role=dev, 98 items)
  S01..S04   held-out speaker 200 recordings (eval27 human_items)
  regression user_orig 23 / user_para 41 / oos50 50 / public100 100
"""
import argparse
import copy
import csv
import hashlib
import json
import sys
import time
import wave
from collections import Counter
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


def sha_file(p):
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def dev98_items():
    rows = [json.loads(l) for l in
            (D / "zcode-training-010" / "BATCH_009_V2.jsonl").read_text(encoding="utf-8").splitlines()
            if l.strip()]
    dev = [r for r in rows if r.get("role") == "dev"]
    if len(dev) != 98:
        raise SystemExit(f"dev98 rows {len(dev)}")
    out = []
    for r in dev:
        p = Path(r["wav"])
        with wave.open(str(p), "rb") as w:
            if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (1, 2, 16000):
                raise SystemExit(f"dev98 format {r['item_id']}")
            pcm = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").copy()
        h = hashlib.sha256(pcm.tobytes()).hexdigest()
        if h != r["sha256"]:
            raise SystemExit(f"dev98 pcm hash mismatch {r['item_id']}")
        out.append({"id": r["item_id"], "set": "dev98", "speaker": "USER", "pcm": pcm,
                    "pcm_sha256": h, "ref_v": r["item_id"], "intent": None, "answer": None,
                    "text": r.get("text")})
    return out


def score_lp30(lp, x):
    task_id = x.get("ref_v")
    ref_intent = x.get("intent")
    ref_answer = x.get("answer")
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
           "exact": "NA", "equiv": "NA", "top3": "NA",
           "exact_rank": "", "equiv_rank": "", "missing_top3": "", "missing_top32": ""}
    same = None
    if task_id is not None:
        truth = core.v[task_id]
        ri, ra = truth["意图"], truth["英文回答"].strip()
        def same(tid):
            xx = core.v[tid]
            return xx["意图"] == ri and xx["英文回答"].strip() == ra
        rec["exact"] = int(t == task_id)
        rec["equiv"] = int(same(t))
        rec["top3"] = int(any(same(core.lookup[core.lib[int(k)]]) for k in order[:3]))
        rec["exact_rank"] = next((p + 1 for p, k in enumerate(order)
                                  if core.lookup[core.lib[int(k)]] == task_id), "")
    elif ref_intent is not None and ref_answer is not None:
        ra = ref_answer.strip()
        def same(tid):
            xx = core.v[tid]
            return xx["意图"] == ref_intent and xx["英文回答"].strip() == ra
        rec["equiv"] = int(same(t))
        rec["top3"] = int(any(same(core.lookup[core.lib[int(k)]]) for k in order[:3]))
    if same is not None:
        ranks = [p + 1 for p, k in enumerate(order) if same(core.lookup[core.lib[int(k)]])]
        er = min(ranks) if ranks else ""
        rec["equiv_rank"] = er
        rec["missing_top3"] = int(not ranks or er > 3)
        rec["missing_top32"] = int(not ranks or er > 32)
    return rec


def aggregate(rows):
    def eq(v):
        return str(v) == "1"
    out = {"n": len(rows),
           "exact": sum(eq(x["exact"]) for x in rows),
           "equiv": sum(eq(x["equiv"]) for x in rows),
           "top3": sum(eq(x["top3"]) for x in rows),
           "confirm": sum(x["new"] == "confirm" for x in rows),
           "confirm_ok": sum(x["new"] == "confirm" and eq(x["equiv"]) for x in rows),
           "confirm_err": sum(x["new"] == "confirm" and str(x["equiv"]) == "0" for x in rows),
           "missing_top3": sum(int(x["missing_top3"]) for x in rows if x["missing_top3"] != ""),
           "missing_top32": sum(int(x["missing_top32"]) for x in rows if x["missing_top32"] != ""),
           "has_truth": sum(x["missing_top32"] != "" for x in rows)}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--sets", required=True, help="comma list: dev98,S01..S04,regression")
    ap.add_argument("--step", type=int, default=400)
    ap.add_argument("--outdir", default=str(HERE))
    ap.add_argument("--threads", type=int, default=1)
    args = ap.parse_args()
    if args.threads > 2:
        raise SystemExit("CPU limit is 2 threads")
    torch.set_num_threads(args.threads)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    model, ck = E24.strict_load(args.ckpt, "cpu")
    model.eval()
    cfg0 = core.cfg
    assert cfg0["trim"]["abs_floor_rms"] == 0.02
    wide = copy.deepcopy(cfg0)
    wide["trim"]["abs_floor_rms"] = 0.005
    P7 = core.P7
    model_file_sha = sha_file(args.ckpt)
    all_summary = {"task": "030 ZCode-A", "model": args.model, "ckpt": args.ckpt,
                   "ckpt_file_sha256": model_file_sha,
                   "weight_sha256": ck.get("weight_sha256"),
                   "params": sum(p.numel() for p in model.parameters()), "step": args.step,
                   "policy": "chosen = wide(0.005) iff trigger and peak<0.04 else cfg0(0.02); actual tensor used",
                   "sets": {}}
    for name in [s.strip() for s in args.sets.split(",") if s.strip()]:
        t0 = time.time()
        if name == "dev98":
            items = dev98_items()
        elif name == "regression":
            items = E24._sets_regression()
        elif name in ("S01", "S02", "S03", "S04"):
            items = E27.human_items(name)
        else:
            raise SystemExit(f"unknown set {name}")
        rows = []
        for x in items:
            pcm = x["pcm"]
            _, info = E23.recommend(pcm, cfg0, P7)
            trigger = bool(info.get("trigger"))
            peak = float(info.get("peak", 0.0))
            peak04 = trigger and peak < 0.04
            cfg = wide if peak04 else cfg0
            cache_dir = HERE / "evalcache"
            cache_dir.mkdir(exist_ok=True)
            fkey = hashlib.sha256(pcm.tobytes()).hexdigest() + f"__{cfg0['param_hash']}__{cfg['trim']['abs_floor_rms']}"
            fpath = cache_dir / (fkey + ".npy")
            if fpath.exists():
                feat = torch.from_numpy(np.load(fpath))
            else:
                feat = P7.process(pcm, cfg)["feat"]
                tmp = cache_dir / (fkey + ".tmp.npy")
                np.save(tmp, feat.detach().cpu().numpy().astype(np.float32))
                tmp.replace(fpath)
            lp = E27.forward(model, feat)
            pred = score_lp30(lp, x)
            row = {"model": args.model, "set": x["set"], "id": x["id"],
                   "speaker": x.get("speaker", ""), "pcm_sha256": x.get("pcm_sha256"),
                   "model_weight_sha256": ck.get("weight_sha256"),
                   "trigger": int(trigger), "peak": round(peak, 6),
                   "p20": round(float(info.get("p20", 0.0)), 6), "peak04": int(peak04),
                   "config_floor": 0.005 if peak04 else 0.02,
                   **{k: pred[k] for k in ("cand1", "cand2", "cand3", "score1", "score2", "score3",
                                           "margin", "spf", "free_decode", "regret", "base_gate",
                                           "old", "new", "neg_gap", "exact", "equiv", "top3",
                                           "exact_rank", "equiv_rank", "missing_top3", "missing_top32")},
                   "ref_v": x.get("ref_v"), "ref_intent": x.get("intent") or (core.v.get(x.get("ref_v"), {}) or {}).get("意图"),
                   "ref_answer": x.get("answer") or (core.v.get(x.get("ref_v"), {}) or {}).get("英文回答")}
            rows.append(row)
        csvp = outdir / f"EVAL30_{args.model}_{name}.csv"
        with csvp.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        summ = {"n": len(rows), "all": aggregate(rows), "by_set": {}}
        for s in sorted({r["set"] for r in rows}):
            summ["by_set"][s] = aggregate([r for r in rows if r["set"] == s])
        summ["wall_s"] = round(time.time() - t0, 2)
        (outdir / f"EVAL30_{args.model}_{name}.json").write_text(
            json.dumps(summ, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        all_summary["sets"][name] = summ
        print(json.dumps({"model": args.model, "set": name, "all": summ["all"],
                          "wall_s": summ["wall_s"]}, ensure_ascii=False), flush=True)
    (outdir / f"EVAL30_{args.model}_summary.json").write_text(
        json.dumps(all_summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
