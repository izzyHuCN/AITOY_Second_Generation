"""018 ZCode-A · evaluation on the required sets.

Sets
  dev200      S04, all 200 allocated development recordings (never trained)
  user64      user's 64 first reads, split 23 original / 41 paraphrases (3 item repeats
              stay separate; FR-D2-06 re-record excluded: only take_kind=first counts)
  diag40      controller held-out 40 takes
  hist98      historical dev 98
  f011        011 first-pass 100 (Harness-C first100, PCM-matched)
  oos50       out-of-library 50 (development only, never a pass criterion)

Scoring columns stay separate from the reference columns so Harness-C can consume the
scoring side without the key. Top-1 is scored as strict V, same intent+answer, and top-3
same intent+answer. Decisions use the frozen MODEL_READY thresholds.
"""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
import wave
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
V5 = D / "015" / "ZCode-A" / "trainpkg_v5"
for _p in (str(V5), str(D / "zcode-asr-007"), str(D / "zcode-gpu-006"), str(D / "zcode-gpu-005")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import eval5  # noqa: E402
import ctcscore  # noqa: E402
import pipeline7 as P7  # noqa: E402

R = D / "018_录音预审"
VINDEX = D / "harness-desktop-005" / "corpus" / "v_index.jsonl"
QUEUE = D / "016" / "Harness-D" / "live-20261214" / "queue" / "first_read_2days.jsonl"
DATA = D / "016" / "Harness-D" / "live-20261214" / "data"
REVIEW1000 = D.parents[2] / "review-1000" / "dialogue-1000.jsonl"
SRC = Path("<USER_HOME>/Documents/xwechat_files/[removed]/msg/file/2026-12")
S04_OUTER = SRC / "录音.zip"
S04_MEMBER = "录音/04/33f6e39befa9-5-S04.zip"


def jsonl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8-sig").splitlines() if l.strip()]


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def pcm_of(raw):
    with wave.open(io.BytesIO(raw)) as w:
        return hashlib.sha256(w.readframes(w.getnframes())).hexdigest()


def read_wav_bytes(raw):
    with wave.open(io.BytesIO(raw)) as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 16000)
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").copy()


def norm(s):
    return " ".join(re.findall(r"[a-z0-9]+", s.lower().replace("'", "").replace("’", "")))


def dev200():
    outer = zipfile.ZipFile(S04_OUTER)
    z = zipfile.ZipFile(io.BytesIO(outer.read(S04_MEMBER)))
    rows = csvrows(R / "dev.csv")
    assert len(rows) == 200
    out = []
    for r in rows:
        raw = z.read(r["file"])
        if sha_bytes(raw) != r["sha256"] or pcm_of(raw) != r["pcm_sha256"]:
            raise SystemExit(f"dev200 hash mismatch {r['id']}")
        out.append({"set": "dev200", "id": r["id"], "pcm": read_wav_bytes(raw),
                    "pcm_sha256": r["pcm_sha256"], "speaker": r["speaker"]})
    return out


def user64():
    queue = {r["item_id"]: r for r in jsonl(QUEUE)}
    # 23 "original" = normalised text equals one of the 1,000 base sentences (v_index);
    # the other 41 are paraphrases. dialogue-1000 is a different expanded set and is not
    # used for this label.
    review = {norm(r["text"]) for r in jsonl(VINDEX)}
    out = []
    for a in jsonl(DATA / "attempts.jsonl"):
        if a.get("take_kind") != "first":
            continue
        q = queue[a["item_id"]]
        label = "original" if norm(q["text"]) in review else "paraphrase"
        p = DATA / a["audio_path"]
        raw = p.read_bytes()
        if sha_bytes(raw) != a["audio_sha256"] and a.get("audio_sha256"):
            # audio file may be re-encoded; PCM is the scored object and is checked below
            pass
        pcm = read_wav_bytes(raw)
        got = hashlib.sha256(pcm.tobytes()).hexdigest()
        if a.get("pcm_sha256") and got != a["pcm_sha256"]:
            raise SystemExit(f"user64 pcm mismatch {a['item_id']}: {got[:12]}")
        out.append({"set": f"user64_{'orig' if label == 'original' else 'para'}",
                    "id": a["item_id"], "text": q["text"], "intent": q["intent"],
                    "answer": q["answer"], "context_text": q.get("context_text"),
                    "pcm": pcm, "pcm_sha256": got, "label": label})
    assert len(out) == 64, len(out)
    cnt = Counter(x["label"] for x in out)
    assert cnt == {"original": 23, "paraphrase": 41}, cnt
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--sets", default="dev200,user64,diag40,hist98,f011,oos50")
    ap.add_argument("--topk", type=int, default=10)
    args = ap.parse_args()
    torch.set_num_threads(1)

    ck = torch.load(args.ckpt, map_location="cpu", weights_only=True)
    if ck.get("strides") != [2, 1]:
        raise SystemExit(f"refusing: strides {ck.get('strides')} != [2,1]")
    mr = json.loads((D / "zcode-training-010" / "MODEL_READY.json").read_text(encoding="utf-8"))
    thr = mr["decision"]
    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    idx = {r["v_id"]: r for r in (json.loads(l) for l in VINDEX.read_text(encoding="utf-8").splitlines())}
    lib, ref_to_tid = P7.library()
    nchar = np.array([max(1, len(ctcscore.encode(t))) for t in lib], dtype=np.float64)
    model, meta = P7.load_ctc(args.ckpt, torch.device("cpu"))
    version = {"model": meta.get("run_id") or args.tag, "weight_sha256": meta.get("weight_sha256"),
               "pipeline_hash": pipe["param_hash"], "ranker": mr["ranker"]["version"],
               "decision": thr}

    base = eval5.load_sets()
    sets = {"dev200": dev200(), "user64_orig": [], "user64_para": []}
    u = user64()
    sets["user64"] = u
    sets["user64_orig"] = [x for x in u if x["label"] == "original"]
    sets["user64_para"] = [x for x in u if x["label"] == "paraphrase"]
    for name in ("diag40", "hist98", "f011", "oos50"):
        for r in base[name]:
            x = dict(r)
            x["set"] = name
            if "wav" in x:
                x["pcm_sha256"] = x.get("pcm_sha256") or x.get("pcm")
                x["pcm"] = P7.read_wav(x["wav"])
            sets[name] = sets.get(name, []) + [x]

    def ref_of(x):
        if x.get("intent"):
            return {"text": x.get("text"), "intent": x["intent"], "answer": x.get("answer"),
                    "context_text": x.get("context_text")}
        return idx.get(x["id"], {}) or {}

    rows = []
    cache = HERE / "data" / "eval_feat"
    cache.mkdir(parents=True, exist_ok=True)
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
                np.savez_compressed(tmp, f=farr.astype(np.float16))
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
            ref = ref_of(x)
            rv = ref.get("v_id") or x.get("ref_v") or (x["id"] if x["id"] in idx else None)

            def same(tid):
                if not tid:
                    return False
                t = idx.get(tid, {}) or {}
                return bool(ref.get("intent")) and t.get("intent") == ref.get("intent") and \
                    ((t.get("answer") or "").strip() == (ref.get("answer") or "").strip())

            top3 = any(same(ref_to_tid.get(lib[int(j)])) for j in order[:3])
            spf = float(scores[int(order[0])]) / T
            margin = float(s[int(order[0])] - s[int(order[1])])
            dec = ("accept" if spf >= thr["accept_per_frame"] and margin >= thr["min_margin"]
                   else ("confirm" if spf >= thr["confirm_per_frame"] else "reject"))
            rec = {"set": name, "id": x["id"], "pcm_sha256": x.get("pcm_sha256"),
                   "model": version["model"], "weight_sha256": version["weight_sha256"],
                   "pipeline_hash": version["pipeline_hash"], "ranker": version["ranker"],
                   "decision": dec, "spf": round(spf, 4), "margin": round(margin, 4),
                   "top1_tid": top, "exact": int(rv is not None and top == rv),
                   "equiv": int(same(top)), "top3": int(top3),
                   "ref_v": rv, "ref_text": ref.get("text"), "ref_intent": ref.get("intent"),
                   "ref_answer": ref.get("answer"), "ref_context_text": ref.get("context_text")}
            for k in range(args.topk):
                j = int(order[k]) if k < len(order) else None
                rec[f"cand{k + 1}"] = ref_to_tid.get(lib[j]) if j is not None else None
                rec[f"cand{k + 1}_score"] = round(float(s[j]), 4) if j is not None else None
            rows.append(rec)

    out = {"tag": args.tag, "ckpt": args.ckpt, "version": version, "sets": {}}
    for name in args.sets.split(","):
        xs = [x for x in rows if x["set"] == name]
        if not xs:
            continue
        acc_ok = sum(1 for x in xs if x["decision"] == "accept" and x["equiv"])
        acc_bad = sum(1 for x in xs if x["decision"] == "accept" and not x["equiv"])
        conf_ok = sum(1 for x in xs if x["decision"] == "confirm" and x["equiv"])
        conf_bad = sum(1 for x in xs if x["decision"] == "confirm" and not x["equiv"])
        out["sets"][name] = {"n": len(xs), "exact": sum(x["exact"] for x in xs),
                             "equiv": sum(x["equiv"] for x in xs), "top3": sum(x["top3"] for x in xs),
                             "decision": dict(Counter(x["decision"] for x in xs)),
                             "accept_correct": acc_ok, "accept_wrong": acc_bad,
                             "confirm_correct": conf_ok, "confirm_wrong": conf_bad}
    if out["sets"]:
        with (HERE / f"EVAL18_{args.tag}.csv").open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader(); w.writerows(rows)
    (HERE / f"EVAL18_{args.tag}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                                  encoding="utf-8")
    print(json.dumps(out["sets"], ensure_ascii=False))
    print(json.dumps({k: v["n"] for k, v in out["sets"].items()}))


if __name__ == "__main__":
    main()
