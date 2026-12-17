"""019 ZCode-A · unified FP32 evaluation.

Fixes versus 018 eval:
  * FP32 feature cache only (data/eval_feat32); 018 used fp16 cache, so every 018
    checkpoint is re-scored here in FP32 and the fp16/fp32 differences are reported
    separately (see compare_precision.py).
  * user items: strict V comes from R/fix.csv (23 original items); paraphrases report
    strict V as NA; 23 original / 41 paraphrase / 17 follow-up / 3 overlap repeats are
    reported as separate sets.
  * OOS50 keeps all 50 PCM rows (20 distinct content IDs); metrics are reported per
    PCM trial and per content ID, never by deduplicating rows.
Outputs: CAND_<tag>.jsonl (de-labelled candidates/scores for H-C/H-D),
KEY_<tag>.jsonl (reference key), HD_EVENTS_<tag>.jsonl (decision events, no labels),
EVAL19_<tag>.json/.csv.
"""
import argparse
import csv
import hashlib
import io
import json
import os
import sys
import wave
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
A = D / "018" / "ZCode-A"
R = D / "018_总控验收"
V5 = D / "015" / "ZCode-A" / "trainpkg_v5"
for _p in (str(V5), str(D / "zcode-asr-007"), str(D / "zcode-gpu-006"), str(D / "zcode-gpu-005"),
           str(A)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import ctcscore  # noqa: E402
import pipeline7 as P7  # noqa: E402
import eval5  # noqa: E402
import eval18 as E18  # noqa: E402

VINDEX = D / "harness-desktop-005" / "corpus" / "v_index.jsonl"
QUEUE = D / "016" / "Harness-D" / "live-20261214" / "queue" / "first_read_2days.jsonl"
DATA = D / "016" / "Harness-D" / "live-20261214" / "data"
FIX = R / "fix.csv"


def jsonl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8-sig").splitlines() if l.strip()]


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def norm(s):
    import re
    return " ".join(re.findall(r"[a-z0-9]+", s.lower().replace("'", "").replace("’", "")))


def expected_v():
    out = {}
    for r in csvrows(FIX):
        if r.get("expected"):
            out[r["item"]] = r["expected"]
    return out


def user_sets():
    queue = {r["item_id"]: r for r in jsonl(QUEUE)}
    vtext = {norm(r["text"]) for r in jsonl(VINDEX)}
    exp = expected_v()
    items = []
    for a in jsonl(DATA / "attempts.jsonl"):
        if a.get("take_kind") != "first":
            continue
        q = queue[a["item_id"]]
        label = "original" if norm(q["text"]) in vtext else "paraphrase"
        p = DATA / a["audio_path"]
        raw = p.read_bytes()
        with wave.open(io.BytesIO(raw)) as w:
            pcm = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").copy()
        got = hashlib.sha256(pcm.tobytes()).hexdigest()
        if a.get("pcm_sha256") and got != a["pcm_sha256"]:
            raise SystemExit(f"user pcm mismatch {a['item_id']}")
        items.append({"set": "user64", "id": a["item_id"], "text": q["text"],
                      "intent": q["intent"], "answer": q["answer"],
                      "context_text": q.get("context_text"), "label": label,
                      "followup": bool(q.get("requires_context")),
                      "overlap": bool(q.get("overlap_of")),
                      "pcm": pcm, "pcm_sha256": got,
                      "expected_v": exp.get(a["item_id"])})
    assert len(items) == 64, len(items)
    out = {"user_orig": [x for x in items if x["label"] == "original"],
           "user_para": [x for x in items if x["label"] == "paraphrase"],
           "user_follow": [x for x in items if x["followup"]],
           "user_overlap": [x for x in items if x["overlap"]]}
    for k, v in out.items():
        for x in v:
            x["set"] = k
    assert len(out["user_orig"]) == 23 and len(out["user_para"]) == 41
    assert len(out["user_follow"]) == 17 and len(out["user_overlap"]) == 3
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--sets", default="dev200,user_orig,user_para,user_follow,user_overlap,"
                                     "diag40,hist98,f011,oos50")
    ap.add_argument("--topk", type=int, default=10)
    args = ap.parse_args()
    torch.set_num_threads(1)

    ck = torch.load(args.ckpt, map_location="cpu", weights_only=True)
    if ck.get("strides") != [2, 1]:
        raise SystemExit(f"refusing strides {ck.get('strides')}")
    mr = json.loads((D / "zcode-training-010" / "MODEL_READY.json").read_text(encoding="utf-8"))
    thr = mr["decision"]
    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    idx = {r["v_id"]: r for r in jsonl(VINDEX)}
    lib, ref_to_tid = P7.library()
    nchar = np.array([max(1, len(ctcscore.encode(t))) for t in lib], dtype=np.float64)
    model, meta = P7.load_ctc(args.ckpt, torch.device("cpu"))

    sets = {"dev200": E18.dev200()}
    sets.update(user_sets())
    base = eval5.load_sets()
    for name in ("diag40", "hist98", "f011", "oos50"):
        rows = []
        for r in base[name]:
            x = dict(r)
            x["set"] = name
            if "wav" in x:
                x["pcm_sha256"] = x.get("pcm_sha256") or x.get("pcm")
                x["pcm"] = P7.read_wav(x["wav"])
            rows.append(x)
        sets[name] = rows

    cache = HERE / "data" / "eval_feat32"
    cache.mkdir(parents=True, exist_ok=True)
    rows = []
    for name in args.sets.split(","):
        for x in sets[name]:
            pcm = x["pcm"]
            key = f"{x.get('pcm_sha256') or hashlib.sha256(pcm.tobytes()).hexdigest()}__{pipe['param_hash']}"
            cf = cache / f"{key}.npz"
            if cf.exists():
                try:
                    feat = torch.from_numpy(np.load(cf)["f"].astype(np.float32))
                except Exception:
                    cf.unlink(missing_ok=True)
                    feat = P7.process(pcm, pipe)["feat"]
            else:
                feat = P7.process(pcm, pipe)["feat"]
            if not cf.exists():
                farr = feat.numpy() if hasattr(feat, "numpy") else np.asarray(feat)
                tmp = cf.with_suffix(f".{os.getpid()}.tmp.npz")
                np.savez_compressed(tmp, f=farr.astype(np.float32))
                try:
                    tmp.replace(cf)
                except OSError:
                    try:
                        tmp.unlink(missing_ok=True)
                    except OSError:
                        pass
            with torch.no_grad():
                logp = model(feat.transpose(0, 1).unsqueeze(0)).log_softmax(-1)[0]
                scores, ok, status = ctcscore.batch_scores(logp, lib, torch.device("cpu"))
            T = int(logp.shape[0])
            s = scores / nchar
            order = np.argsort(s)[::-1]
            top = ref_to_tid.get(lib[int(order[0])])
            ref = idx.get(x["id"], {}) if not x.get("intent") else x
            ref_v = x.get("expected_v")
            if ref_v is None and name in ("dev200", "diag40", "hist98", "f011"):
                ref_v = x["id"] if x["id"] in idx else None

            def same(tid):
                if not tid:
                    return False
                t = idx.get(tid, {}) or {}
                return bool(ref.get("intent")) and t.get("intent") == ref.get("intent") and \
                    (t.get("answer") or "").strip() == (ref.get("answer") or "").strip()

            top3 = any(same(ref_to_tid.get(lib[int(j)])) for j in order[:3])
            spf = float(scores[int(order[0])]) / T
            margin = float(s[int(order[0])] - s[int(order[1])])
            dec = ("accept" if spf >= thr["accept_per_frame"] and margin >= thr["min_margin"]
                   else ("confirm" if spf >= thr["confirm_per_frame"] else "reject"))
            rec = {"set": name, "id": x["id"], "model": meta.get("run_id") or args.tag,
                   "weight_sha256": meta.get("weight_sha256"),
                   "pipeline_hash": pipe["param_hash"], "ranker": mr["ranker"]["version"],
                   "decision": dec, "spf": round(spf, 4), "margin": round(margin, 4),
                   "top1_tid": top,
                   "exact": ("NA" if ref_v is None else int(top == ref_v)),
                   "equiv": int(same(top)), "top3": int(top3),
                   "ref_v": ref_v,
                   "ref_text": ref.get("text") or x.get("text"),
                   "ref_intent": ref.get("intent"), "ref_answer": ref.get("answer"),
                   "ref_context_text": ref.get("context_text") or x.get("context_text"),
                   "label": x.get("label")}
            for k in range(args.topk):
                j = int(order[k]) if k < len(order) else None
                rec[f"cand{k + 1}"] = ref_to_tid.get(lib[j]) if j is not None else None
                rec[f"cand{k + 1}_score"] = round(float(s[j]), 4) if j is not None else None
            rows.append(rec)

    out = {"tag": args.tag, "ckpt": args.ckpt,
           "version": {"model": meta.get("run_id") or args.tag,
                       "weight_sha256": meta.get("weight_sha256"),
                       "pipeline_hash": pipe["param_hash"], "ranker": mr["ranker"]["version"],
                       "decision": thr, "precision": "fp32_cache_and_fp32_forward"},
           "sets": {}}
    for name in args.sets.split(","):
        xs = [x for x in rows if x["set"] == name]
        if not xs:
            continue
        strict = [x for x in xs if x["exact"] != "NA"]
        acc = [x for x in xs if x["decision"] == "accept"]
        conf = [x for x in xs if x["decision"] == "confirm"]
        out["sets"][name] = {
            "n": len(xs),
            "strict_n": len(strict), "strict": sum(int(x["exact"]) for x in strict) if strict else "NA",
            "equiv": sum(x["equiv"] for x in xs), "top3": sum(x["top3"] for x in xs),
            "decision": dict(Counter(x["decision"] for x in xs)),
            "accept_correct": sum(x["equiv"] for x in acc),
            "accept_wrong": sum(1 - x["equiv"] for x in acc),
            "confirm_correct": sum(x["equiv"] for x in conf),
            "confirm_wrong": sum(1 - x["equiv"] for x in conf),
        }
    # OOS dual denominator
    oos = [x for x in rows if x["set"] == "oos50"]
    if oos:
        ids = Counter(x["id"] for x in oos)
        acc_ids = {x["id"] for x in oos if x["decision"] == "accept"}
        out["oos"] = {"pcm_trials": len(oos), "content_ids": len(ids),
                      "pcm_accept": sum(1 for x in oos if x["decision"] == "accept"),
                      "id_any_accept": len(acc_ids),
                      "id_all_accept": sum(1 for i, n in ids.items()
                                           if all(x["decision"] == "accept" for x in oos if x["id"] == i))}

    with (HERE / f"EVAL19_{args.tag}.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    (HERE / f"EVAL19_{args.tag}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                                  encoding="utf-8")
    # de-labelled candidates / keys / H-D events
    cand, key, ev = [], [], []
    for x in rows:
        cand.append({"set": x["set"], "id": x["id"], "model": x["model"],
                     "weight_sha256": x["weight_sha256"], "pipeline_hash": x["pipeline_hash"],
                     "ranker": x["ranker"], "decision": x["decision"], "spf": x["spf"],
                     "margin": x["margin"], "top1_tid": x["top1_tid"],
                     "candidates": [{"tid": x[f"cand{k}"], "score": x[f"cand{k}_score"]}
                                    for k in range(1, 11) if x.get(f"cand{k}")]})
        key.append({"set": x["set"], "id": x["id"], "ref_v": x["ref_v"], "ref_text": x["ref_text"],
                    "ref_intent": x["ref_intent"], "ref_answer": x["ref_answer"],
                    "ref_context_text": x["ref_context_text"], "label": x["label"]})
        ev.append({"set": x["set"], "id": x["id"], "event": "candidate",
                   "decision": x["decision"], "top1_tid": x["top1_tid"],
                   "candidates": [x[f"cand{k}"] for k in range(1, 11) if x.get(f"cand{k}")],
                   "spf": x["spf"], "margin": x["margin"]})
    for name, data in (("CAND", cand), ("KEY", key), ("HD_EVENTS", ev)):
        with (HERE / f"{name}_{args.tag}.jsonl").open("w", encoding="utf-8") as f:
            for x in data:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
    print(json.dumps(out["sets"], ensure_ascii=False))
    if oos:
        print(json.dumps(out["oos"], ensure_ascii=False))


if __name__ == "__main__":
    main()
