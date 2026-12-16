#!/usr/bin/env python3
"""Cloud helper for 032 ZCode-B: fixed train-manifest creation and validation
loss/CER evaluation for the pure-public X1 package.

Usage:
  python cloud_valid_eval.py make-train-manifest --manifest manifest.csv \
      --split PUBLIC31_SPLIT.json --out run/manifest_train500.csv
  python cloud_valid_eval.py eval --manifest manifest.csv \
      --split PUBLIC31_SPLIT.json --ckpt run/p500.pt --out run/val_metrics.json

The evaluation set is the fixed speaker-disjoint validation split (440 rows,
39 speakers). Random-start evaluation uses torch.manual_seed(20261215) fresh
CTCNet(64,96,64), matching public_train.py initialization, with no training.
"""
import argparse
import csv
import hashlib
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F


def sha_file(p):
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def edit_distance(a, b):
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1,
                           prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def state_sha(model):
    h = hashlib.sha256()
    sd = model.state_dict()
    for k in sorted(sd):
        h.update(k.encode())
        h.update(sd[k].detach().cpu().numpy().tobytes())
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("make-train-manifest")
    p1.add_argument("--manifest", required=True)
    p1.add_argument("--split", required=True)
    p1.add_argument("--out", required=True)
    p2 = sub.add_parser("eval")
    p2.add_argument("--manifest", required=True)
    p2.add_argument("--split", required=True)
    p2.add_argument("--ckpt", default=None)
    p2.add_argument("--out", required=True)
    p2.add_argument("--device", default="cuda")
    ap.add_argument("--seed", type=int, default=20261215)
    args = ap.parse_args()

    here = Path.cwd()
    sys.path.insert(0, str(here))
    import frontend
    import model_x1

    if args.cmd == "make-train-manifest":
        split = json.loads(Path(args.split).read_text(encoding="utf-8"))
        train_ids = set(split["train_sample_ids"])
        val_ids = set(split["val_sample_ids"])
        assert not (train_ids & val_ids)
        rows = list(csv.DictReader(Path(args.manifest).open(encoding="utf-8-sig")))
        fields = list(rows[0].keys())
        out_rows = [r for r in rows if r["sample_id"] in train_ids]
        assert len(out_rows) == split["train_rows"] == 2480, len(out_rows)
        assert {r["speaker"] for r in out_rows}.isdisjoint(
            {r["speaker"] for r in rows if r["sample_id"] in val_ids})
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        with Path(args.out).open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
            w.writeheader()
            w.writerows(out_rows)
        print(json.dumps({"out": args.out, "rows": len(out_rows),
                          "sha256": sha_file(args.out),
                          "speakers": len({r["speaker"] for r in out_rows}),
                          "val_rows": split["val_rows"],
                          "speaker_overlap": []}, ensure_ascii=False))
        return

    device = torch.device(args.device)
    if args.device == "cuda" and not torch.cuda.is_available():
        raise SystemExit("CUDA_UNAVAILABLE")
    split = json.loads(Path(args.split).read_text(encoding="utf-8"))
    val_ids = set(split["val_sample_ids"])
    rows = [r for r in csv.DictReader(Path(args.manifest).open(encoding="utf-8-sig"))
            if r["sample_id"] in val_ids]
    assert len(rows) == split["val_rows"] == 440
    cfg = json.loads((here / "pipeline.json").read_text(encoding="utf-8"))
    torch.set_num_threads(1)
    feats = []
    feasible = []
    for r in rows:
        pcm = frontend.read_wav(here / r["audio_relpath"])
        feat = frontend.process(pcm, cfg)["feat"]
        feats.append(feat)
        lab = frontend.encode(frontend.normalize(r["text"]))
        feasible.append(bool(lab) and frontend.conv_len(int(feat.shape[0])) >=
                        len(lab) + frontend.label_repeats(lab))
    n_infeasible = sum(1 for x in feasible if not x)
    eval_ids = [i for i in range(len(rows)) if feasible[i]]
    order = sorted(eval_ids, key=lambda i: int(feats[i].shape[0]))

    def evaluate(model, label):
        model.eval()
        total_loss = 0.0
        total_frames = 0
        target_chars = 0
        with_letters = 0
        edits = 0
        ref_chars = 0
        n = 0
        t_start = time.time()
        with torch.no_grad():
            for start in range(0, len(order), 8):
                idxs = order[start:start + 8]
                Tmax = max(int(feats[i].shape[0]) for i in idxs)
                x = torch.zeros(len(idxs), 40, Tmax, dtype=torch.float32)
                lens = []
                for j, ii in enumerate(idxs):
                    ft = feats[ii]
                    x[j, :, :ft.shape[0]] = ft.transpose(0, 1)
                    lens.append(int(ft.shape[0]))
                logits = model(x.to(device), lengths=lens)
                for j, ii in enumerate(idxs):
                    L = model.conv_len(lens[j])
                    if L!=frontend.conv_len(lens[j]) or logits.size(1)!=model.conv_len(max(lens)): raise RuntimeError("CTC length mismatch")
                    lp = logits[j, :L].log_softmax(-1)
                    ref = frontend.normalize(rows[ii]["text"])
                    lab = frontend.encode(ref)
                    tgt = torch.tensor([lab], dtype=torch.long, device=device)
                    l_t = torch.tensor([L], dtype=torch.long, device=device)
                    t_l = torch.tensor([len(lab)], dtype=torch.long, device=device)
                    loss = F.ctc_loss(lp.unsqueeze(1), tgt, l_t, t_l,
                                      blank=0, reduction="sum", zero_infinity=False)
                    lv = float(loss.detach())
                    if math.isfinite(lv):
                        total_loss += lv
                    else:
                        raise RuntimeError("nonfinite CTC loss")
                    total_frames += L
                    target_chars += len(lab)
                    # greedy CTC decode
                    ids = lp.argmax(-1).detach().cpu().tolist()
                    with_letters += int(any(token>=3 for token in ids))
                    out = []
                    prev = -1
                    for k in ids:
                        if k != prev and k != 0:
                            out.append(frontend.VOCAB[k])
                        prev = k
                    hyp = "".join(out).strip()
                    edits += edit_distance(hyp, ref)
                    ref_chars += len(ref)
                    n += 1
        return {
            "label": label, "rows": n,
            "with_letters": with_letters, "feasible_rows": n, "infeasible_rows_excluded": n_infeasible,
            "ctc_loss_sum": round(total_loss, 6),
            "loss_per_utterance": round(total_loss / n, 6),
            "loss_per_ref_char": round(total_loss / max(1, target_chars), 6),
            "loss_per_valid_frame": round(total_loss / max(1, total_frames), 6),
            "cer": round(edits / max(1, ref_chars), 6),
            "edit_distance_sum": edits,
            "ref_char_count": ref_chars,
            "target_char_count": target_chars,
            "valid_frame_count": total_frames,
            "eval_seconds": round(time.time() - t_start, 3),
        }

    torch.manual_seed(args.seed)
    random_net = model_x1.CTCNet(64, 96, 64).to(device)
    res = {
        "task": "032-ZCode-B-cloud-validation-eval",
        "device": args.device,
        "cuda_device": torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu",
        "val_rows": len(rows),
        "val_speakers": len({r["speaker"] for r in rows}),
        "seed": args.seed,
        "split": args.split,
        "split_sha256": sha_file(args.split),
        "metrics": {},
    }
    res["metrics"]["random_init"] = evaluate(random_net, "random_init_seed_20261215")
    res["metrics"]["random_init"]["weight_sha256"] = state_sha(random_net)
    if args.ckpt:
        ck = torch.load(args.ckpt, map_location="cpu", weights_only=True)
        if ck.get("package_marker") != "pure_public_033_x1_full" or ck["manifest_sha256"]!=sha_file(here/"train.csv"): raise RuntimeError("Invalid checkpoint or manifest")
        trained = model_x1.CTCNet(64, 96, 64)
        trained.load_state_dict(ck["model"], strict=True)
        trained = trained.to(device)
        res["metrics"]["checkpoint"] = evaluate(trained, str(args.ckpt))
        res["metrics"]["checkpoint"]["weight_sha256"] = state_sha(trained)
        res["metrics"]["checkpoint"]["checkpoint_step"] = int(ck.get("step", -1))
        res["metrics"]["checkpoint"]["checkpoint_manifest_sha256"] = ck.get("manifest_sha256")
        res["metrics"]["checkpoint"]["checkpoint_sha256"] = sha_file(args.ckpt)
        for k in ("loss_per_utterance", "loss_per_ref_char", "loss_per_valid_frame",
                  "cer"):
            res["metrics"][f"delta_{k}"] = round(
                res["metrics"]["checkpoint"][k] - res["metrics"]["random_init"][k], 6)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n",
                              encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
