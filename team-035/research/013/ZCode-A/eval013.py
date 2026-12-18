"""013 ZCode-A · paired evaluation for the 013 short runs.

Sets
  dev40      40 takes held out from the 200 (10 per stratum) -- same session as train160,
             a diagnostic split, never an independent blind test
  dev98      the original 98 dev takes (historical, used for selection before)
  fresh011   the 100 confirmed 011 recordings (regression only; never trained on)
  pubdev38   out-of-library adult probe

Scoring uses the frozen ranker/thresholds unless --calib overrides them; references are
only read here, never by the model.

Writes EVAL013_<tag>.json and EVAL013_<tag>.csv.
"""
import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
for _p in (str(D / "zcode-asr-007"), str(D / "zcode-gpu-006"), str(D / "zcode-gpu-005")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import ctcscore  # noqa: E402
import pipeline7 as P7  # noqa: E402

VINDEX = D / "harness-desktop-005" / "corpus" / "v_index.jsonl"
PKG200 = D / "012-output" / "Harness-D" / "live-20261212" / "TRAIN_PACKAGE_200"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--sets", default="dev40,dev98")
    ap.add_argument("--calib", default=str(D / "zcode-training-010" / "MODEL_READY.json"))
    ap.add_argument("--device", default="cpu")
    args = ap.parse_args()
    torch.set_num_threads(1)

    mr = json.loads(Path(args.calib).read_text(encoding="utf-8"))
    thr = mr["decision"]
    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    idx = {r["v_id"]: r for r in (json.loads(l) for l in VINDEX.read_text(encoding="utf-8").splitlines())}
    lib, ref_to_tid = P7.library()
    nchar = np.array([max(1, len(ctcscore.encode(t))) for t in lib], dtype=np.float64)
    device = torch.device(args.device)
    model, _ = P7.load_ctc(args.ckpt, device)

    def load_set(name):
        if name == "dev40":
            sp = json.loads((HERE / "trainpkg_v3" / "datasets" / "split_200.json").read_text(encoding="utf-8"))
            rows = []
            for x in sp["dev40"]:
                r = next(r for r in (json.loads(l) for l in (PKG200 / "usable.jsonl").read_text(encoding="utf-8").splitlines())
                         if r["v_id"] == x["v_id"])
                rows.append({"id": x["v_id"], "ref": r["text"], "wav": r["audio_path"], "stratum": r["stratum"]})
            return rows
        if name == "dev98":
            rows = [json.loads(l) for l in (D / "zcode-training-010" / "BATCH_009_V2.jsonl").read_text(encoding="utf-8").splitlines()]
            return [{"id": r["item_id"], "ref": r["text"], "wav": r["wav"], "stratum": "dev"} for r in rows if r["role"] == "dev"]
        if name == "fresh011":
            q = {r["item_id"]: r for r in (json.loads(l) for l in (D / "harness-fresh-011" / "recording" / "queue_100.jsonl").read_text(encoding="utf-8").splitlines())}
            out = []
            for r in (json.loads(l) for l in (D / "harness-fresh-011" / "FRESH_READY.jsonl").read_text(encoding="utf-8").splitlines()):
                out.append({"id": r["item_id"], "ref": q[r["item_id"]]["text"],
                            "wav": str(D / "harness-fresh-011" / "recording" / r["audio_path"]), "stratum": q[r["item_id"]]["topic"]})
            return out
        if name == "pubdev38":
            rows = [json.loads(l) for l in (D / "harness-semantic-009" / "public-real" / "DEV_MANIFEST_009.jsonl").read_text(encoding="utf-8").splitlines()]
            return [{"id": r["sample_id"], "ref": r["reference_text"], "wav": r["audio_path"], "stratum": "oos"} for r in rows]
        raise KeyError(name)

    out = []
    for name in args.sets.split(","):
        for r in load_set(name):
            feat = P7.process(P7.read_wav(r["wav"]), pipe)["feat"]
            with torch.no_grad():
                logp = model(feat.transpose(0, 1).unsqueeze(0).to(device)).log_softmax(-1)[0]
                scores, ok, status = ctcscore.batch_scores(logp, lib, device)
            T = int(logp.shape[0])
            s = scores / nchar
            order = np.argsort(s)[::-1]
            top = ref_to_tid.get(lib[int(order[0])])
            ref = idx.get(r["id"], {})
            topi = idx.get(top or "", {}) or {}
            same = bool(ref.get("intent")) and topi.get("intent") == ref.get("intent") and \
                (topi.get("answer") or "").strip() == (ref.get("answer") or "").strip()
            top3 = False
            for j in order[:3]:
                m = idx.get(ref_to_tid.get(lib[int(j)]) or "", {}) or {}
                if m.get("intent") == ref.get("intent") and (m.get("answer") or "").strip() == (ref.get("answer") or "").strip():
                    top3 = True
                    break
            spf = float(scores[int(order[0])]) / T
            margin = float(s[int(order[0])] - s[int(order[1])])
            dec = ("accept" if spf >= thr["accept_per_frame"] and margin >= thr["min_margin"]
                   else ("confirm" if spf >= thr["confirm_per_frame"] else "reject"))
            out.append({"set": name, "id": r["id"], "stratum": r["stratum"], "top": top,
                        "exact": int(top == r["id"]), "equiv": int(same), "top3": int(top3),
                        "decision": dec, "spf": round(spf, 4), "margin": round(margin, 4)})

    res = {"tag": args.tag, "ckpt": args.ckpt, "sets": {}}
    for name in args.sets.split(","):
        xs = [x for x in out if x["set"] == name]
        res["sets"][name] = {"n": len(xs), "exact": sum(x["exact"] for x in xs),
                             "equiv": sum(x["equiv"] for x in xs), "top3": sum(x["top3"] for x in xs),
                             "decision": dict(Counter(x["decision"] for x in xs)),
                             "by_stratum": {k: {"n": sum(1 for x in xs if x["stratum"] == k),
                                                "equiv": sum(x["equiv"] for x in xs if x["stratum"] == k)}
                                            for k in sorted({x["stratum"] for x in xs})}}
    with (HERE / f"EVAL013_{args.tag}.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    (HERE / f"EVAL013_{args.tag}.json").write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n",
                                                   encoding="utf-8")
    print(json.dumps(res["sets"], ensure_ascii=False))


if __name__ == "__main__":
    main()
