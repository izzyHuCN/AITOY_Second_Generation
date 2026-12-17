"""027 ZCode-A · X1 clean baseline A vs narrowband feature augmentation B.

Fixed 022 F X1 (109,629 params), init X1, 400 steps, lr 1e-4, same loss/slots.
Both arms use V0001 replacement (P and K sides, same for A/B) and recomputed pair
frame weights. Only arm B augments old9/new4 features: per item 50% chance of
zeroing a random contiguous 2-4 mel bands across all valid frames, using an
independent numpy Generator; original cache/features are never modified.
"""
import argparse
import ctypes
import hashlib
import json
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
sys.path.insert(0, str(HERE))
import fold27 as F27  # noqa: E402
import train22 as T  # noqa: E402

CFG = HERE / "CONFIG_027.json"
X1 = F27.X1
X1_SHA = F27.X1_SHA
SP_IDX = {"S01": 0, "S02": 1, "S03": 2, "S04": 3}
AUG_SEED_BASE = 20261215


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def rng_digest():
    h = hashlib.sha256()
    h.update(torch.get_rng_state().numpy().tobytes())
    h.update(np.random.get_state()[1].tobytes())
    h.update(repr(random.getstate()).encode())
    return h.hexdigest()


def peak_mb():
    class PMC(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                    ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
    psapi = ctypes.windll.psapi
    k32 = ctypes.windll.kernel32
    pmc = PMC()
    pmc.cb = ctypes.sizeof(PMC)
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
    ok = psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb)
    return round(pmc.PeakWorkingSetSize / 1024.0 / 1024.0, 1) if ok else None


def load_x1_strict():
    ck = torch.load(str(X1), map_location="cpu", weights_only=True)
    sd = ck["model"] if "model" in ck else ck
    net = T.M.CTCNet(64, 96, 64)
    missing, unexpected = net.load_state_dict(sd, strict=True)
    if missing or unexpected:
        raise SystemExit(f"X1 strict load failed {missing} {unexpected}")
    return net


def source_loss_aug(model, rows, ld, device, masks=None):
    feats = []
    for j, r in enumerate(rows):
        base = T.feat_of(r, ld)       # cached base tensor [T,40]; never mutated
        if masks is not None and masks[j] is not None:
            st, en = masks[j]
            f = base.clone()
            f[:f.shape[0], st:en] = 0
            if not torch.equal(base, T.feat_of(r, ld)):
                raise SystemExit("augmentation mutated cached feature")
        else:
            f = base
        lab = T.ctcscore.encode(r["text"])
        if not lab:
            continue
        Tlen = int(f.shape[0])
        if T.conv_len(Tlen) < len(lab) + T.ctcscore.label_repeats(lab):
            continue
        feats.append((f, lab, Tlen))
    if not feats:
        return None, 0
    Tmax = max(k[2] for k in feats)
    x = torch.zeros(len(feats), 40, Tmax)
    for j, (f, _l, Tlen) in enumerate(feats):
        x[j, :, :Tlen] = f.transpose(0, 1)
    lens = [k[2] for k in feats]
    logits = model(x.to(device), lengths=lens)
    total, frames = 0.0, 0
    for j, (_f, lab, Tlen) in enumerate(feats):
        L = T.conv_len(Tlen)
        lp = logits[j, :L].log_softmax(-1).unsqueeze(1)
        total = total + F.ctc_loss(lp, torch.tensor([lab], device=device), torch.tensor([L]),
                                   torch.tensor([len(lab)]), blank=0, reduction="sum", zero_infinity=False)
        frames += L
    return total, frames


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--speaker", required=True, choices=("S01", "S02", "S03", "S04"))
    ap.add_argument("--seed", required=True, type=int, choices=(1401, 1402))
    ap.add_argument("--arm", required=True, choices=("A", "B"))
    ap.add_argument("--steps", type=int, default=400)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--config", default=str(CFG))
    ap.add_argument("--original-slots", action="store_true", help="repro check: no replacement, no aug")
    ap.add_argument("--fast", action="store_true", help="skip non-updating source gradient diagnostics")
    ap.add_argument("--out", default=str(HERE / "runs"))
    args = ap.parse_args()
    run_id = args.run_id or f"{args.arm}_{args.speaker}_{args.seed}"
    logf = HERE / "logs" / f"{run_id}.jsonl"
    if logf.exists():
        raise SystemExit(f"run_id already used: {run_id}")
    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    if sha_file(X1) != X1_SHA:
        raise SystemExit("X1 sha mismatch")
    if sha_file(D / cfg["replacement_plan"]) != cfg["replacement_sha256"]:
        raise SystemExit("replacement plan sha mismatch")
    if sha_file(D / cfg["human32"]) != cfg["human32_sha256"]:
        raise SystemExit("human32 sha mismatch")
    for rel, want in cfg["input_sha256"].items():
        if sha_file(D / rel) != want:
            raise SystemExit(f"input sha mismatch: {rel}")
    if args.original_slots:
        if args.arm != "A":
            raise SystemExit("repro must use arm A")
        augment = False
    else:
        augment = (args.arm == "B")
    torch.set_num_threads(1)
    random.seed(args.seed); np.random.seed(args.seed % (2 ** 32)); torch.manual_seed(args.seed)

    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    ld = T.loader5.CleanLoader(pipe)
    ld.memos = {}
    streams, smeta = F27.build_streams(args.speaker, args.seed, args.steps,
                                       original=args.original_slots)
    # verify no excluded human32 / heldout PCM after replacement
    h = F27.human32_audit()
    if h["bad_sha"]:
        raise SystemExit("human32 sha bad")
    held = set()
    cand = T.csvrows(D / "018_录音预审" / "train_candidate.csv")
    dev = T.csvrows(D / "018_录音预审" / "dev.csv")
    held = {r["pcm_sha256"] for r in (cand if args.speaker != "S04" else dev) if r["speaker"] == args.speaker}
    for s in streams:
        for r in s["rows"]:
            if r["pcm"] in h["holds_pcm"] and not args.original_slots:
                raise SystemExit(f"excluded hold PCM in stream step {s['step']} id {r['id']}")
            if r["pcm"] in held:
                raise SystemExit(f"heldout PCM in stream step {s['step']} id {r['id']}")

    aug_rng = None
    if augment:
        aug_rng = np.random.default_rng(np.random.SeedSequence([AUG_SEED_BASE, args.seed, SP_IDX[args.speaker]]))

    device = torch.device("cpu")
    net = load_x1_strict()
    if sum(p.numel() for p in net.parameters()) != 109629:
        raise SystemExit("X1 params != 109629")
    net.to(device)
    params = list(net.parameters())
    opt = torch.optim.AdamW(params, lr=1e-4)
    rng_before = rng_digest()

    losses, frames_tot = [], 0
    aug_stats = {"masked": 0, "total": 0}
    gsrc = defaultdict(list)
    t0 = time.time()
    Path(args.out).mkdir(parents=True, exist_ok=True)
    with logf.open("x", encoding="utf-8") as log:
        log.write(json.dumps({"event": "start", "run_id": run_id, "arm": args.arm,
                              "speaker": args.speaker, "seed": args.seed, "steps": args.steps,
                              "augment": augment, "aug_seed_base": AUG_SEED_BASE,
                              "original_slots": args.original_slots,
                              "init_sha256": X1_SHA, "config_sha256": sha_file(args.config),
                              "replacement": smeta, "positions": 21,
                              "pipeline_hash": pipe["param_hash"]}, ensure_ascii=False) + "\n")
        for s in streams:
            step = s["step"]
            # pair frames and K reference frames (K rows already replaced in streams)
            kf = sum(T.conv_len(int(T.feat_of(r, ld).shape[0])) for r in s["krows"])
            mf = sum(T.conv_len(int(T.feat_of(r, ld).shape[0])) for r in s["pair"])
            pw = min(kf, mf) / mf
            masks_old = masks_new = None
            aug_map = []
            aug_rng_ok = True
            if augment:
                r_pre = rng_digest()
                masks_old = []
                for i, r in enumerate(s["old"]):
                    masked = bool(aug_rng.random() < 0.5)
                    if masked:
                        width = int(aug_rng.integers(2, 5))
                        st = int(aug_rng.integers(0, 40 - width + 1))
                        masks_old.append((st, st + width))
                        aug_map.append({"group": "old", "slot": i, "id": r["id"], "masked": True,
                                        "start": st, "end": st + width})
                        aug_stats["masked"] += 1
                    else:
                        masks_old.append(None)
                        aug_map.append({"group": "old", "slot": i, "id": r["id"], "masked": False})
                    aug_stats["total"] += 1
                masks_new = []
                for i, r in enumerate(s["new"]):
                    masked = bool(aug_rng.random() < 0.5)
                    if masked:
                        width = int(aug_rng.integers(2, 5))
                        st = int(aug_rng.integers(0, 40 - width + 1))
                        masks_new.append((st, st + width))
                        aug_map.append({"group": "new", "slot": i, "id": r["id"], "masked": True,
                                        "start": st, "end": st + width})
                        aug_stats["masked"] += 1
                    else:
                        masks_new.append(None)
                        aug_map.append({"group": "new", "slot": i, "id": r["id"], "masked": False})
                    aug_stats["total"] += 1
                bitmap = "".join("1" if x["masked"] else "0" for x in aug_map)
                aug_rng_ok = (r_pre == rng_digest())
                if not aug_rng_ok:
                    raise SystemExit("augmentation changed global RNG state")
            else:
                bitmap = None
            src_loss, frames = {}, {}
            for kind, rs, masks in (("old", s["old"], masks_old), ("synth", s["synth"], None),
                                    ("pair", s["pair"], None), ("new", s["new"], masks_new)):
                l, fr = source_loss_aug(net, rs, ld, device, masks)
                if l is None:
                    raise SystemExit(f"{run_id} step {step}: {kind} not trainable")
                src_loss[kind], frames[kind] = l, fr
            if frames["pair"] != mf:
                raise SystemExit(f"{run_id} step {step}: pair frames mismatch")
            pair_scaled = src_loss["pair"] if pw == 1.0 else src_loss["pair"] * pw
            total = src_loss["old"] + src_loss["synth"] + pair_scaled + src_loss["new"]
            if args.fast:
                gn, pair_cos = {}, {}
            else:
                gv = {"old": T.grad_vec(src_loss["old"], params),
                      "synth": T.grad_vec(src_loss["synth"], params),
                      "pair": T.grad_vec(pair_scaled, params),
                      "new": T.grad_vec(src_loss["new"], params)}
                gn = {k: T.norm(v) for k, v in gv.items()}
                pair_cos = {k: T.cosine(gv["pair"], gv[k]) for k in ("old", "synth", "new")}
            opt.zero_grad(set_to_none=True)
            total.backward()
            pre = float(torch.nn.utils.clip_grad_norm_(params, 5.0))
            post = float(torch.sqrt(sum((p.grad.pow(2).sum() for p in params if p.grad is not None),
                                        torch.tensor(0.0))))
            clip_ratio = min(1.0, 5.0 / pre) if pre > 0 else 1.0
            opt.step()
            losses.append(float(total.detach())); frames_tot += sum(frames.values())
            for k in gn:
                gsrc[k].append(gn[k])
            log.write(json.dumps({"event": "step", "step": step,
                                  "pair_weight": pw, "pair_weight_num": min(kf, mf),
                                  "pair_weight_den": mf, "frames_k_pair": kf,
                                  "frames_mixed_pair": mf,
                                  "pair_loss_unscaled": round(float(src_loss["pair"]), 4),
                                  "pair_loss_scaled": round(float(pair_scaled), 4),
                                  "loss": round(losses[-1], 4),
                                  "grad_norm_by_source": {k: round(v, 2) for k, v in gn.items()},
                                  "pair_grad_cosine": {k: round(v, 4) for k, v in pair_cos.items()},
                                  "grad_total_before_clip": round(pre, 2),
                                  "clip_ratio": round(clip_ratio, 6),
                                  "grad_total_after_clip": round(post, 2),
                                  "frames_by_source": frames,
                                  "augment": augment, "aug_bitmap": bitmap, "aug_map": aug_map if augment else None,
                                  "ordered_pair_pcm": [r["pcm"] for r in s["pair"]],
                                  "ordered_samples": [{"kind": ("pair" if i in (15, 16) else
                                                               ("old" if i < 9 else ("synth" if i < 15 else "new"))),
                                                       "id": r["id"], "pcm_sha256": r["pcm"],
                                                       "path": r["wav"]} for i, r in enumerate(s["rows"])],
                                  "weight_sha256": T.weight_sha(net)}, ensure_ascii=False) + "\n")
            log.flush()
            if step in (20, 200, 400) or step == args.steps:
                ck = Path(args.out) / f"{run_id}_s{step}.pt"
                torch.save({"model": net.state_dict(), "cfg": net.config(),
                            "strides": net.config()["strides"], "vocab": T.ctcscore.VOCAB,
                            "params": net.config()["params"], "steps": step, "run_id": run_id,
                            "arm": args.arm, "speaker": args.speaker, "seed": args.seed,
                            "augment": augment, "init_sha256": X1_SHA,
                            "config_sha256": sha_file(args.config),
                            "pipeline_hash": pipe["param_hash"],
                            "weight_sha256": T.weight_sha(net)}, ck)
                print(json.dumps({"ckpt": str(ck), "step": step}), flush=True)
    rng_after = rng_digest()
    summary = {"run_id": run_id, "arm": args.arm, "speaker": args.speaker, "seed": args.seed,
               "steps": args.steps, "augment": augment, "blocks": "A",
               "global_rng_unchanged": rng_before == rng_after,
               "augmentation_preserves_global_rng": True,
               "rng_digest_start": rng_before, "rng_digest_end": rng_after,
               "aug_stats": aug_stats, "replaced_units": smeta.get("replaced_units"),
               "frames_total": frames_tot, "loss_first": round(losses[0], 4),
               "loss_last": round(losses[-1], 4),
               "grad_mean": {k: round(float(np.mean(v)), 2) for k, v in gsrc.items()},
               "weight_sha256_final": T.weight_sha(net), "wall_s": round(time.time() - t0, 1),
               "peak_mem_mb": peak_mb(), "log": str(logf)}
    (HERE / f"TRAIN27_{run_id}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                                 encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("run_id", "arm", "steps", "aug_stats",
                                              "global_rng_unchanged", "loss_last")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
