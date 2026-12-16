#!/usr/bin/env python3
"""Standalone pure-public smoke trainer for the 033 X1 full-frame package.

Random X1 initialization (no external/old checkpoint required), relative public
audio only, fixed RNG stream + per-step batch digest, resume with manifest-hash
check, wrong-hash refusal, old-weight refusal, and timeout exit.

Exit codes: 0 ok; 2 verification/license/hash failure; 3 timeout; 4 refused old
or incompatible checkpoint; 5 bad checkpoint/manifest mismatch.
"""
import argparse
import csv
import hashlib
import json
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import numpy as np  # noqa: E402
import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402

import frontend  # noqa: E402
import model_x1  # noqa: E402

PACKAGE_MARK = "pure_public_033_x1_full"
FORMAT_VERSION = 2


def sha_file(p):
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def state_sha(model):
    h = hashlib.sha256()
    sd = model.state_dict()
    for k in sorted(sd):
        h.update(k.encode())
        h.update(sd[k].detach().cpu().numpy().tobytes())
    return h.hexdigest()


def rng_digest(rng):
    st = rng.getstate()
    return hashlib.sha256(json.dumps([st[0], list(st[1]), st[2]]).encode()).hexdigest()


def load_manifest(path):
    with Path(path).open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise SystemExit("empty manifest")
    need = {"sample_id", "text", "audio_relpath", "file_sha256", "pcm_sha256",
            "license_name", "cloud_permission"}
    if not need.issubset(rows[0].keys()):
        raise SystemExit("manifest missing required columns")
    ids = set()
    for r in rows:
        if r["sample_id"] in ids:
            raise SystemExit("duplicate sample_id")
        ids.add(r["sample_id"])
        rel = r["audio_relpath"]
        if rel.startswith("/") or ":" in rel or "\\" in rel or ".." in rel.split("/"):
            print(f"BAD_PATH: {r['sample_id']}", flush=True)
            raise SystemExit(2)
        if r["license_name"] != "CC BY 4.0" or r["cloud_permission"] != "proven_cc_by":
            print(f"LICENSE_REFUSED: {r['sample_id']} {r['license_name']} {r['cloud_permission']}", flush=True)
            raise SystemExit(2)
        p = HERE / rel
        if not p.exists():
            print(f"HASH_MISMATCH: missing file {r['sample_id']}", flush=True)
            raise SystemExit(2)
        raw = p.read_bytes()
        if hashlib.sha256(raw).hexdigest() != r["file_sha256"]:
            print(f"HASH_MISMATCH: file {r['sample_id']}", flush=True)
            raise SystemExit(2)
        try:
            pcm = frontend.read_wav(p)
        except Exception as e:
            print(f"HASH_MISMATCH: wav format {r['sample_id']}: {e}", flush=True)
            raise SystemExit(2)
        if hashlib.sha256(pcm.tobytes()).hexdigest() != r["pcm_sha256"]:
            print(f"HASH_MISMATCH: pcm {r['sample_id']}", flush=True)
            raise SystemExit(2)
        if not r["text"].strip():
            raise SystemExit("empty text")
    return rows


def load_cfg():
    with (HERE / "pipeline.json").open(encoding="utf-8") as f:
        cfg = json.load(f)
    if cfg.get("param_hash") != "06ba6c1b4ce7c054":
        raise SystemExit("pipeline hash mismatch")
    return cfg


def save_ckpt(path, model, opt, rng, step, meta):
    st = rng.getstate()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    torch.save({"model": model.state_dict(), "opt": opt.state_dict(),
                "rng_version": int(st[0]), "rng_internal": [int(x) for x in st[1]],
                "rng_gauss": st[2], "step": int(step),
                "package_marker": PACKAGE_MARK, "format_version": FORMAT_VERSION, **meta}, path)
    return sha_file(path)


def load_ckpt(path, model, opt, rng, meta):
    try:
        ck = torch.load(str(path), map_location="cpu", weights_only=True)
    except Exception as e:
        print(f"REFUSE_OLD_WEIGHT: cannot load {path}: {type(e).__name__}", flush=True)
        raise SystemExit(4)
    if not isinstance(ck, dict) or ck.get("package_marker") != PACKAGE_MARK \
            or ck.get("format_version") != FORMAT_VERSION:
        print(f"REFUSE_OLD_WEIGHT: {path} is not a {PACKAGE_MARK} checkpoint", flush=True)
        raise SystemExit(4)
    for k, v in meta.items():
        if ck.get(k) != v:
            print(f"REFUSE_MISMATCH: {k} {ck.get(k)} != {v}", flush=True)
            raise SystemExit(5)
    try:
        model.load_state_dict(ck["model"], strict=True)
        opt.load_state_dict(ck["opt"])
        rng.setstate((ck["rng_version"], tuple(ck["rng_internal"]), ck["rng_gauss"]))
    except Exception as e:
        print(f"REFUSE_BAD_CHECKPOINT: {type(e).__name__}: {e}", flush=True)
        raise SystemExit(5)
    return int(ck["step"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--steps", type=int, default=8)
    ap.add_argument("--seed", type=int, default=20261215)
    ap.add_argument("--batch", type=int, default=4)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--manifest", default=str(HERE / "manifest.csv"))
    ap.add_argument("--out", default=str(HERE / "run" / "public_x1.pt"))
    ap.add_argument("--log", default=None)
    ap.add_argument("--resume", default=None)
    ap.add_argument("--verify-only", action="store_true")
    ap.add_argument("--timeout-seconds", type=float, default=None)
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument('--device',choices=['cpu','cuda'],required=True)
    args = ap.parse_args()
    if args.device=='cuda' and not torch.cuda.is_available():
        print('CUDA_UNAVAILABLE: refusing CPU fallback')
        return 6
    device=torch.device(args.device)
    t_start = time.time()
    torch.set_num_threads(max(1, args.threads))
    rows = load_manifest(args.manifest)
    cfg = load_cfg()
    if args.verify_only:
        print(json.dumps({"verified_rows": len(rows), "manifest_sha256": sha_file(args.manifest)}))
        return 0
    manifest_sha = sha_file(args.manifest)
    meta = {"manifest_sha256": manifest_sha, "seed": args.seed, "batch_size": args.batch,
            "pipeline_hash": cfg["param_hash"]}
    torch.manual_seed(args.seed)
    net = model_x1.CTCNet(64, 96, 64).to(device)
    if next(net.parameters()).device.type!=device.type: raise RuntimeError('device mismatch')
    meta.update(device=args.device,lr=args.lr)
    print('DEVICE',device,torch.cuda.get_device_name(0) if device.type=='cuda' else 'cpu',flush=True)
    if sum(p.numel() for p in net.parameters()) != 109629:
        raise SystemExit("X1 parameter count mismatch")
    opt = torch.optim.AdamW(list(net.parameters()), lr=args.lr)
    rng = random.Random(args.seed)
    start_step = 0
    if args.resume:
        start_step = load_ckpt(args.resume, net, opt, rng, meta)
    if args.steps < start_step:
        raise SystemExit("steps < checkpoint step")
    logpath = Path(args.log) if args.log else Path(args.out).with_suffix(".jsonl")
    logpath.parent.mkdir(parents=True, exist_ok=True)
    logmode = "a" if args.resume else "w"
    feat_cache = {}
    with logpath.open(logmode, encoding="utf-8") as log:
        if not args.resume:
            log.write(json.dumps({"event": "start", "device": args.device, "package": PACKAGE_MARK,
                                  "manifest_sha256": manifest_sha, "rows": len(rows),
                                  "seed": args.seed, "batch": args.batch,
                                  "pipeline_hash": cfg["param_hash"]}) + "\n")
        for step in range(start_step + 1, args.steps + 1):
            if args.timeout_seconds is not None and time.time() - t_start > args.timeout_seconds:
                print(f"TIMEOUT: exceeded {args.timeout_seconds}s before step {step}", flush=True)
                return 3
            idxs = rng.sample(range(len(rows)), args.batch)
            items = []
            for i in idxs:
                r = rows[i]
                if i not in feat_cache:
                    pcm = frontend.read_wav(HERE / r["audio_relpath"])
                    feat = frontend.process(pcm, cfg)["feat"]
                    feat_cache[i] = torch.as_tensor(feat, dtype=torch.float32)
                feat = feat_cache[i]
                lab = frontend.encode(r["text"])
                if not lab or net.conv_len(int(feat.shape[0])) < len(lab) + frontend.label_repeats(lab):
                    continue
                items.append((i, r, feat, lab, int(feat.shape[0])))
            digest_payload = {"step": step,
                              "sampled": [{"idx": i, "sample_id": rows[i]["sample_id"],
                                           "file_sha256": rows[i]["file_sha256"],
                                           "text": rows[i]["text"]} for i in idxs],
                              "used_idx": [it[0] for it in items]}
            bdig = hashlib.sha256(json.dumps(digest_payload, sort_keys=True,
                                             separators=(",", ":")).encode()).hexdigest()
            rd = rng_digest(rng)
            if not items:
                print(f"NO_FEASIBLE_BATCH step {step}", flush=True)
                return 2
            Tmax = max(it[4] for it in items)
            x = torch.zeros(len(items), 40, Tmax, dtype=torch.float32)
            lens = []
            for j, it in enumerate(items):
                x[j, :, :it[4]] = it[2].transpose(0, 1)
                lens.append(it[4])
            logits = net(x.to(device), lengths=lens)
            if logits.device.type!=device.type: raise RuntimeError('wrong output device')
            if logits.size(1)!=net.conv_len(max(lens)): raise RuntimeError("time dimension mismatch")
            total = 0.0
            frames = 0
            for j, it in enumerate(items):
                L = net.conv_len(it[4])
                if L != frontend.conv_len(it[4]): raise RuntimeError("inconsistent CTC length")
                lp = logits[j, :L].log_softmax(-1).unsqueeze(1)
                total = total + F.ctc_loss(lp, torch.tensor([it[3]], dtype=torch.long, device=device),
                                           torch.tensor([L]), torch.tensor([len(it[3])]),
                                           blank=0, reduction="sum", zero_infinity=False)
                frames += L
            opt.zero_grad(set_to_none=True)
            total.backward()
            gn = float(torch.nn.utils.clip_grad_norm_(list(net.parameters()), 5.0,error_if_nonfinite=True))
            opt.step()
            rec = {"event": "step", "step": step, "batch_digest": bdig, "rng_digest": rd,
                   "loss": round(float(total.detach()), 6), "used": len(items),
                   "skipped": len(idxs) - len(items), "valid_frames": frames,
                   "grad_norm": round(gn, 6), "weight_sha256": state_sha(net),
                   "sample_ids": [it[1]["sample_id"] for it in items]}
            log.write(json.dumps(rec, ensure_ascii=False) + "\n")
            log.flush()
            if step%100==0:
                tmp=Path(str(args.out)+'.part')
                save_ckpt(tmp,net,opt,rng,step,meta)
                tmp.replace(args.out)
        if args.timeout_seconds is not None and time.time() - t_start > args.timeout_seconds:
            print(f"TIMEOUT: exceeded {args.timeout_seconds}s", flush=True)
            return 3
    tmp=Path(str(args.out)+'.part')
    ck_sha=save_ckpt(tmp,net,opt,rng,args.steps,meta)
    tmp.replace(args.out)
    print(json.dumps({"steps": args.steps, "final_weight_sha256": state_sha(net),
                      "checkpoint_sha256": ck_sha, "log": str(logpath),
                      "elapsed_s": round(time.time() - t_start, 2)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
