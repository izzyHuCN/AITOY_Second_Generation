"""013 ZCode-A · reproduce the controller's frozen 200-row replay.

Same frozen candidate (010-X1), same preprocessing (06ba6c1b4ce7c054), same per_char
ranking, no context. Compares my row-level results with 012R_总控复核/X1_200.csv and
writes the paired table the batch asks for.

Writes SCORE200.csv, BASELINE_200.json.
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
Z = HERE.parent
D = Z.parents[0]
OUT12 = D / "012-output"
PKG200 = OUT12 / "Harness-D" / "live-20261212" / "TRAIN_PACKAGE_200"
for _p in (str(D / "zcode-asr-007"), str(D / "zcode-gpu-006"), str(D / "zcode-gpu-005")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import ctcscore  # noqa: E402
import pipeline7 as P7  # noqa: E402

VINDEX = D / "harness-desktop-005" / "corpus" / "v_index.jsonl"


def main():
    torch.set_num_threads(1)
    mr = json.loads((D / "zcode-training-010" / "MODEL_READY.json").read_text(encoding="utf-8"))
    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    thr = mr["decision"]
    idx = {r["v_id"]: r for r in (json.loads(l) for l in VINDEX.read_text(encoding="utf-8").splitlines())}
    lib, ref_to_tid = P7.library()
    nchar = np.array([max(1, len(ctcscore.encode(t))) for t in lib], dtype=np.float64)
    device = torch.device("cpu")
    model, _ = P7.load_ctc(mr["ctc"]["path"], device)

    rows200 = [json.loads(l) for l in (PKG200 / "usable.jsonl").read_text(encoding="utf-8").splitlines()]
    ctrl = {r["id"]: r for r in csv.DictReader((D / "012R_总控复核" / "X1_200.csv").open(encoding="utf-8-sig"))}

    out = []
    for r in rows200:
        feat = P7.process(P7.read_wav(r["audio_path"]), pipe)["feat"]
        with torch.no_grad():
            logp = model(feat.transpose(0, 1).unsqueeze(0).to(device)).log_softmax(-1)[0]
            scores, ok, status = ctcscore.batch_scores(logp, lib, device)
        T = int(logp.shape[0])
        s = scores / nchar
        order = np.argsort(s)[::-1]
        top = ref_to_tid.get(lib[int(order[0])])
        ref = idx.get(r["v_id"], {})
        same = bool(ref.get("intent")) and (idx.get(top or "", {}) or {}).get("intent") == ref.get("intent") and \
            ((idx.get(top or "", {}) or {}).get("answer") or "").strip() == (ref.get("answer") or "").strip()
        top3 = False
        for j in order[:3]:
            t = ref_to_tid.get(lib[int(j)])
            m = idx.get(t or "", {}) or {}
            if m.get("intent") == ref.get("intent") and (m.get("answer") or "").strip() == (ref.get("answer") or "").strip():
                top3 = True
                break
        spf = float(scores[int(order[0])]) / T
        margin = float(s[int(order[0])] - s[int(order[1])])
        dec = ("accept" if spf >= thr["accept_per_frame"] and margin >= thr["min_margin"]
               else ("confirm" if spf >= thr["confirm_per_frame"] else "reject"))
        c = ctrl.get(r["v_id"], {})
        out.append({"v_id": r["v_id"], "stratum": r["stratum"], "topic": r["topic"],
                    "top": top, "my_exact": int(top == r["v_id"]), "my_equiv": int(same),
                    "my_top3": int(top3), "decision": dec, "spf": round(spf, 4),
                    "margin": round(margin, 4),
                    "ctrl_top": c.get("top"), "ctrl_exact": c.get("exact"),
                    "ctrl_equiv": c.get("equiv"), "ctrl_top3": c.get("top3"),
                    "agree_top": int((c.get("top") or "") == (top or "")),
                    "agree_equiv": int(str(c.get("equiv")) == str(int(same)))})

    def blk(xs):
        n = len(xs)
        return {"n": n, "exact": sum(x["my_exact"] for x in xs),
                "equiv": sum(x["my_equiv"] for x in xs), "top3": sum(x["my_top3"] for x in xs),
                "decision": dict(Counter(x["decision"] for x in xs))}

    summary = {"candidate": mr["version"], "pipeline": pipe["param_hash"], "ranker": mr["ranker"]["version"],
               "all": blk(out),
               "controller_reported": {"equiv": 132, "top3": 163, "exact": 116},
               "agreement": {"top": sum(x["agree_top"] for x in out),
                             "equiv": sum(x["agree_equiv"] for x in out)},
               "by_stratum": {k: blk([x for x in out if x["stratum"] == k])
                              for k in sorted({x["stratum"] for x in out})},
               "by_topic": {k: blk([x for x in out if x["topic"] == k])
                            for k in sorted({x["topic"] for x in out})}}
    with (HERE / "SCORE200.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    (HERE / "BASELINE_200.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")
    print(json.dumps({"all": summary["all"], "agreement": summary["agreement"],
                      "by_stratum": {k: (v["equiv"], v["n"]) for k, v in summary["by_stratum"].items()}},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
