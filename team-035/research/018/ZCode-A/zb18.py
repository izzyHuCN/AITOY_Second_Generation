"""018 ZCode-A · offline Z-B preprocessing comparison, AFTER the main experiment.

Same weights, same sets (S04 dev200, user64 split, OOS50), three trim variants:
  fixed 0.020 (main pipeline), fixed 0.005, adaptive (highest 20 ms frame RMS < 0.06
  -> 0.005 else 0.020). Only the absolute RMS floor changes; margin/peak factor and
  everything else in P7 stay fixed.
"""
import argparse
import copy
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
V5 = D / "015" / "ZCode-A" / "trainpkg_v5"
for _p in (str(V5), str(D / "zcode-asr-007"), str(D / "zcode-gpu-006"), str(D / "zcode-gpu-005"),
           str(HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import ctcscore  # noqa: E402
import pipeline7 as P7  # noqa: E402
import eval18 as E  # noqa: E402

VINDEX = E.VINDEX


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--tag", required=True)
    args = ap.parse_args()
    torch.set_num_threads(1)
    ck = torch.load(args.ckpt, map_location="cpu", weights_only=True)
    mr = json.loads((D / "zcode-training-010" / "MODEL_READY.json").read_text(encoding="utf-8"))
    thr = mr["decision"]
    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    idx = {r["v_id"]: r for r in (json.loads(l) for l in VINDEX.read_text(encoding="utf-8").splitlines())}
    lib, ref_to_tid = P7.library()
    nchar = np.array([max(1, len(ctcscore.encode(t))) for t in lib], dtype=np.float64)
    model, meta = P7.load_ctc(args.ckpt, torch.device("cpu"))

    sets = {"dev200": E.dev200()}
    u = E.user64()
    sets["user64_orig"] = [x for x in u if x["label"] == "original"]
    sets["user64_para"] = [x for x in u if x["label"] == "paraphrase"]
    sets["oos50"] = [{**x, "pcm": P7.read_wav(x["wav"]) if "wav" in x else x["pcm"]}
                     for x in E.eval5.load_sets()["oos50"]]

    def ref_of(x):
        if x.get("intent"):
            return {"intent": x["intent"], "answer": x.get("answer")}
        return idx.get(x["id"], {}) or {}

    def variant_feat(pcm, name):
        cfg = copy.deepcopy(pipe)
        if name == "fixed005":
            cfg["trim"]["abs_floor_rms"] = 0.005
        elif name == "adaptive":
            fr = P7._rms_frames(np.asarray(pcm, dtype=np.int16), int(16000 * cfg["trim"]["frame_ms"] / 1000))
            hi = float(fr.max()) if fr is not None and len(fr) else 0.0
            cfg["trim"]["abs_floor_rms"] = 0.005 if hi < 0.06 else 0.02
        out = P7.process(pcm, cfg)
        return out["feat"], out["trim"]

    rows, stats = [], {}
    for variant in ("fixed020", "fixed005", "adaptive"):
        spans = []
        for name, items in sets.items():
            for x in items:
                feat, tr = variant_feat(x["pcm"], variant)
                spans.append((tr[1] - tr[0]) / 16000.0)
                with torch.no_grad():
                    logp = model(feat.transpose(0, 1).unsqueeze(0)).log_softmax(-1)[0]
                    scores, ok, status = ctcscore.batch_scores(logp, lib, torch.device("cpu"))
                T = int(logp.shape[0])
                s = scores / nchar
                order = np.argsort(s)[::-1]
                top = ref_to_tid.get(lib[int(order[0])])
                ref = ref_of(x)
                def same(tid):
                    if not tid:
                        return False
                    t = idx.get(tid, {}) or {}
                    return bool(ref.get("intent")) and t.get("intent") == ref["intent"] and \
                        (t.get("answer") or "").strip() == (ref.get("answer") or "").strip()
                top3 = any(same(ref_to_tid.get(lib[int(j)])) for j in order[:3])
                spf = float(scores[int(order[0])]) / T
                margin = float(s[int(order[0])] - s[int(order[1])])
                dec = ("accept" if spf >= thr["accept_per_frame"] and margin >= thr["min_margin"]
                       else ("confirm" if spf >= thr["confirm_per_frame"] else "reject"))
                rows.append({"variant": variant, "set": name, "id": x["id"], "decision": dec,
                             "equiv": int(same(top)), "top3": int(top3),
                             "spf": round(spf, 4), "margin": round(margin, 4),
                             "trim_seconds": round(spans[-1], 3)})
        stats[variant] = {"mean_trim_seconds": round(float(np.mean(spans)), 3)}
        for name in sets:
            xs = [r for r in rows if r["variant"] == variant and r["set"] == name]
            stats[variant][name] = {
                "n": len(xs), "equiv": sum(r["equiv"] for r in xs), "top3": sum(r["top3"] for r in xs),
                "decision": dict(Counter(r["decision"] for r in xs)),
                "accept_correct": sum(1 for r in xs if r["decision"] == "accept" and r["equiv"]),
                "accept_wrong": sum(1 for r in xs if r["decision"] == "accept" and not r["equiv"]),
                "confirm_correct": sum(1 for r in xs if r["decision"] == "confirm" and r["equiv"]),
                "confirm_wrong": sum(1 for r in xs if r["decision"] == "confirm" and not r["equiv"]),
            }
    out = {"task": "018 ZCode-A", "kind": "zb_preprocess", "ckpt": args.ckpt,
           "weight_sha256": meta.get("weight_sha256"), "note": "offline diagnostic only; "
           "not used to change the main experiment", "stats": stats}
    (HERE / f"ZB_018_{args.tag}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                                 encoding="utf-8")
    with (HERE / f"ZB_018_{args.tag}.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
