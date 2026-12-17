"""024 ZCode-A · isolated copy of 023/ZCode-A/train23.py for width experiments.

--width x1     : exact old-width control (new_weight 1.0, reproduces 022 F / 020 P).
--width c250k  : load X1 strictly into the small net, widen via Q/widen24.build_candidate
                 with the fold seed, then create the optimizer (all new params included).
Loss: full new4 (new_weight 1.0), pair frame weighting unchanged; strict c250k handling.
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

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
A22 = D / "022" / "ZCode-A"
Q23 = D / "023_总控验收"
sys.path.insert(0, str(A22))
sys.path.insert(0, str(Q23))
import train22 as T  # noqa: E402
import widen24  # noqa: E402

CFG = HERE / "CONFIG_024.json"
X1 = D / "zcode-training-010" / "runs" / "ctc9_X1.pt"
X1_SHA = "b5c0d286f520a5b5db2a4144cf6383e3cbb4e09fc1beb293f2d07fe22822fb82"
SRC_C1, SRC_C2, SRC_H = 64, 96, 64


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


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
    h = k32.GetCurrentProcess()
    ok = psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb)
    if not ok:
        return None
    return round(pmc.PeakWorkingSetSize / 1024.0 / 1024.0, 1)


def load_x1_strict():
    ck = torch.load(X1, map_location="cpu", weights_only=True)
    sd = ck["model"] if "model" in ck else ck
    net = T.M.CTCNet(SRC_C1, SRC_C2, SRC_H)
    missing, unexpected = net.load_state_dict(sd, strict=True)
    if missing or unexpected:
        raise SystemExit(f"X1 strict load failed {missing} {unexpected}")
    return net


def new_slices(m, grads=False):
    """Slices of the widened parts. grads=True reads the base parameter's .grad
    (slices themselves are non-leaf views and have no .grad)."""
    H = m.h
    def g(p):
        t = p.grad if grads else p.detach()
        return t
    if grads and any(p.grad is None for p in m.parameters()):
        return {}
    d = {
        "conv1": [g(m.conv1.weight)[SRC_C1:], g(m.conv1.bias)[SRC_C1:]],
        "conv2_out": [g(m.conv2.weight)[SRC_C2:]],
        "conv2_in": [g(m.conv2.weight)[:, SRC_C1:]],
        "gru_fwd": [g(m.gru.weight_ih_l0).view(3, H, -1)[:, SRC_H:, :],
                    g(m.gru.weight_hh_l0).view(3, H, H)[:, SRC_H:, :],
                    g(m.gru.bias_ih_l0).view(3, H)[:, SRC_H:],
                    g(m.gru.bias_hh_l0).view(3, H)[:, SRC_H:]],
        "gru_bwd": [g(m.gru.weight_ih_l0_reverse).view(3, H, -1)[:, SRC_H:, :],
                    g(m.gru.weight_hh_l0_reverse).view(3, H, H)[:, SRC_H:, :],
                    g(m.gru.bias_ih_l0_reverse).view(3, H)[:, SRC_H:],
                    g(m.gru.bias_hh_l0_reverse).view(3, H)[:, SRC_H:]],
        "gru_cols": [g(m.gru.weight_hh_l0).view(3, H, H)[:, :, SRC_H:],
                     g(m.gru.weight_hh_l0_reverse).view(3, H, H)[:, :, SRC_H:]],
        "fc": [g(m.fc.weight).reshape(m.fc.out_features, 2, H)[:, :, SRC_H:]],
    }
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--speaker", required=True, choices=("S01", "S02", "S03", "S04"))
    ap.add_argument("--seed", required=True, type=int, choices=(1401, 1402))
    ap.add_argument("--steps", type=int, default=400)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--width", required=True, choices=("x1", "c250k"))
    ap.add_argument("--new-weight", type=float, default=1.0)
    ap.add_argument("--config", default=str(CFG))
    ap.add_argument("--out", default=str(HERE / "runs"))
    args = ap.parse_args()
    if args.new_weight != 1.0:
        raise SystemExit("024 requires --new-weight 1.0")
    run_id = args.run_id or f"{'C250' if args.width == 'c250k' else 'X1'}_{args.speaker}_{args.seed}"
    logf = HERE / "logs" / f"{run_id}.jsonl"
    if logf.exists():
        raise SystemExit(f"run_id already used: {run_id}")
    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    if sha_file(X1) != X1_SHA:
        raise SystemExit("X1 sha mismatch")
    for rel, want in cfg["input_sha256"].items():
        if sha_file(D / rel) != want:
            raise SystemExit(f"input sha mismatch: {rel}")
    torch.set_num_threads(1)
    random.seed(args.seed); np.random.seed(args.seed % (2 ** 32)); torch.manual_seed(args.seed)

    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    ld = T.loader5.CleanLoader(pipe)
    ld.memos = {}
    old, new = ld.target_old(), ld.new200()
    local = T.local_pool()
    streams = T.build_fold(args.speaker, args.seed, args.steps, old, new, local)

    device = torch.device("cpu")
    src = load_x1_strict()
    n_src = sum(p.numel() for p in src.parameters())
    if args.width == "x1":
        net = src
        src = None
    else:
        net = widen24.build_candidate(src, T.M, args.seed)
        if net.c1 != 96 or net.c2 != 160 or net.h != 96:
            raise SystemExit("c250k shape mismatch")
    n_net = sum(p.numel() for p in net.parameters())
    net.to(device)
    params = list(net.parameters())
    opt = torch.optim.AdamW(params, lr=1e-4)
    opt_ids = {id(p) for g in opt.param_groups for p in g["params"]}
    if opt_ids != {id(p) for p in params}:
        raise SystemExit("optimizer does not include every parameter")
    slices = new_slices(net) if args.width == "c250k" else {}
    init_slices = {k: [t.detach().clone() for t in vs] for k, vs in slices.items()}

    losses, frames_tot = [], 0
    gsrc = defaultdict(list)
    t0 = time.time()
    Path(args.out).mkdir(parents=True, exist_ok=True)
    with logf.open("x", encoding="utf-8") as log:
        log.write(json.dumps({"event": "start", "run_id": run_id, "fold": f"{args.speaker}_{args.seed}",
                              "heldout": args.speaker, "seed": args.seed, "width": args.width,
                              "params": n_net, "init": str(X1), "init_sha256": X1_SHA,
                              "config_sha256": sha_file(args.config), "new4_scale": 1.0,
                              "steps": args.steps, "positions": 21,
                              "pipeline_hash": pipe["param_hash"],
                              "widen": "023_总控验收/widen24.py build_candidate seed=%d" % args.seed
                              if args.width == "c250k" else None},
                             ensure_ascii=False) + "\n")
        for s in streams:
            step = s["step"]
            kf = sum(T.conv_len(int(T.feat_of(r, ld).shape[0])) for r in s["krows"])
            mf = sum(T.conv_len(int(T.feat_of(r, ld).shape[0])) for r in s["pair"])
            wnum, wden = min(kf, mf), mf
            pw = wnum / wden
            src_loss, frames = {}, {}
            for kind, rs in (("old", s["old"]), ("synth", s["synth"]),
                             ("pair", s["pair"]), ("new", s["new"])):
                l, fr = T.source_loss(net, rs, ld, device)
                if l is None:
                    raise SystemExit(f"{run_id} step {step}: {kind} not trainable")
                src_loss[kind], frames[kind] = l, fr
            if frames["pair"] != mf:
                raise SystemExit(f"{run_id} step {step}: pair frame mismatch")
            pair_scaled = src_loss["pair"] if pw == 1.0 else src_loss["pair"] * pw
            total = src_loss["old"] + src_loss["synth"] + pair_scaled + src_loss["new"]
            gv = {"old": T.grad_vec(src_loss["old"], params),
                  "synth": T.grad_vec(src_loss["synth"], params),
                  "pair": T.grad_vec(pair_scaled, params),
                  "new": T.grad_vec(src_loss["new"], params)}
            gn = {k: T.norm(v) for k, v in gv.items()}
            pair_cos = {k: T.cosine(gv["pair"], gv[k]) for k in ("old", "synth", "new")}
            opt.zero_grad(set_to_none=True)
            total.backward()
            ngrad = {}
            if args.width == "c250k":
                gs = new_slices(net, grads=True)
                for name, vs in gs.items():
                    ngrad[name] = round(float(torch.sqrt(sum(
                        (t.pow(2).sum() for t in vs), torch.tensor(0.0)))), 4)
            pre = float(torch.nn.utils.clip_grad_norm_(params, 5.0))
            post = float(torch.sqrt(sum((p.grad.pow(2).sum() for p in params if p.grad is not None),
                                        torch.tensor(0.0))))
            clip_ratio = min(1.0, 5.0 / pre) if pre > 0 else 1.0
            opt.step()
            ndisp = {}
            if args.width == "c250k" and step in (1, 2, 20, 200, 400):
                for name, vs in slices.items():
                    ndisp[name] = round(float(torch.sqrt(sum(
                        ((t.detach() - i0).pow(2).sum() for t, i0 in zip(vs, init_slices[name])),
                        torch.tensor(0.0)))), 6)
            losses.append(float(total.detach())); frames_tot += sum(frames.values())
            for k in gn:
                gsrc[k].append(gn[k])
            log.write(json.dumps({"event": "step", "step": step,
                                  "pair_weight": pw, "pair_weight_num": wnum, "pair_weight_den": wden,
                                  "frames_k_pair": kf, "frames_mixed_pair": mf,
                                  "new4_scale": 1.0,
                                  "new_loss_unscaled": round(float(src_loss["new"]), 4),
                                  "pair_loss_unscaled": round(float(src_loss["pair"]), 4),
                                  "pair_loss_scaled": round(float(pair_scaled), 4),
                                  "loss": round(losses[-1], 4),
                                  "grad_norm_by_source": {k: round(v, 2) for k, v in gn.items()},
                                  "new_slice_grad": ngrad, "new_slice_disp": ndisp,
                                  "pair_grad_cosine": {k: round(v, 4) for k, v in pair_cos.items()},
                                  "grad_total_before_clip": round(pre, 2), "clip_ratio": round(clip_ratio, 6),
                                  "grad_total_after_clip": round(post, 2),
                                  "frames_by_source": frames,
                                  "ordered_pair_pcm": [r["pcm"] for r in s["pair"]],
                                  "ordered_samples": [{"kind": ("pair" if i in (15, 16) else
                                                               ("old" if i < 9 else ("synth" if i < 15 else "new"))),
                                                       "id": r["id"], "pcm_sha256": r["pcm"],
                                                       "path": r["wav"]} for i, r in enumerate(s["rows"])],
                                  "weight_sha256": T.weight_sha(net)}, ensure_ascii=False) + "\n")
            log.flush()
            if step in (20, 200, 400) or step == args.steps:
                ck = Path(args.out) / f"{run_id}_s{step}.pt"
                torch.save({"opt": opt.state_dict(), "model": net.state_dict(), "cfg": net.config(),
                            "strides": net.config()["strides"], "vocab": T.ctcscore.VOCAB,
                            "params": net.config()["params"], "steps": step, "run_id": run_id,
                            "width": args.width, "speaker": args.speaker, "seed": args.seed,
                            "init": str(X1), "init_sha256": X1_SHA,
                            "config_sha256": sha_file(args.config),
                            "pipeline_hash": pipe["param_hash"],
                            "weight_sha256": T.weight_sha(net)}, ck)
                print(json.dumps({"ckpt": str(ck), "step": step}), flush=True)
    summary = {"run_id": run_id, "width": args.width, "speaker": args.speaker, "seed": args.seed,
               "steps": args.steps, "params": n_net, "init_sha256": X1_SHA,
               "config_sha256": sha_file(args.config),
               "frames_total": frames_tot, "loss_first": round(losses[0], 4),
               "loss_last": round(losses[-1], 4),
               "grad_mean": {k: round(float(np.mean(v)), 2) for k, v in gsrc.items()},
               "weight_sha256_final": T.weight_sha(net),
               "wall_s": round(time.time() - t0, 1), "peak_mem_mb": peak_mb(),
               "log": str(logf)}
    (HERE / f"TRAIN24_{run_id}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                                 encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("run_id", "width", "params", "frames_total",
                                              "loss_last", "wall_s", "peak_mem_mb")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
