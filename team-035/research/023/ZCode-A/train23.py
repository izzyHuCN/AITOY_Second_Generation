"""023 ZCode-A · scale ONLY the new4 group loss by 0.25.

Everything else (old9, synth6, pair weighting, samples, denominators, clip) is the
022 fold recipe. Uses train22's verified fold builder / loader but a new loss loop so
the 022 code is not modified.
"""
import argparse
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
sys.path.insert(0, str(A22))
import train22 as T  # noqa: E402

CFG = HERE / "CONFIG_023.json"


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--speaker", required=True, choices=("S01", "S02", "S03", "S04"))
    ap.add_argument("--seed", required=True, type=int, choices=(1401, 1402))
    ap.add_argument("--steps", type=int, default=400)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--new-weight", type=float, default=0.25)
    ap.add_argument("--config", default=str(CFG))
    ap.add_argument("--out", default=str(HERE / "runs"))
    args = ap.parse_args()
    run_id = args.run_id or f"W_{args.speaker}_{args.seed}"
    logf = HERE / "logs" / f"{run_id}.jsonl"
    if logf.exists():
        raise SystemExit(f"run_id already used: {run_id}")
    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    if args.new_weight != 1.0 and cfg.get("new4_scale") != 0.25:
        raise SystemExit("config new4_scale != 0.25")
    if sha_file(D / cfg["init"]) != cfg["init_sha256"]:
        raise SystemExit("init sha mismatch")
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
    net = T.M.build("x1_109k")
    T.M.load_init(net, D / cfg["init"], device)
    net.to(device)
    params = list(net.parameters())
    opt = torch.optim.AdamW(params, lr=1e-4)

    losses, frames_tot = [], 0
    gsrc = defaultdict(list)
    t0 = time.time()
    Path(args.out).mkdir(parents=True, exist_ok=True)
    with logf.open("x", encoding="utf-8") as log:
        log.write(json.dumps({"event": "start", "run_id": run_id, "fold": f"{args.speaker}_{args.seed}",
                              "heldout": args.speaker, "seed": args.seed,
                              "init": cfg["init"], "init_sha256": cfg["init_sha256"],
                              "new4_scale": args.new_weight, "config_sha256": sha_file(args.config),
                              "steps": args.steps, "positions": 21,
                              "pipeline_hash": pipe["param_hash"],
                              "watch": "new4 loss scaled only; no sample/denominator/clip change"},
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
            nw = float(args.new_weight)
            new_scaled = src_loss["new"] if nw == 1.0 else src_loss["new"] * nw
            total = src_loss["old"] + src_loss["synth"] + pair_scaled + new_scaled
            gv = {"old": T.grad_vec(src_loss["old"], params),
                  "synth": T.grad_vec(src_loss["synth"], params),
                  "pair": T.grad_vec(pair_scaled, params),
                  "new": T.grad_vec(new_scaled, params)}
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
                                  "pair_weight": pw, "pair_weight_num": wnum, "pair_weight_den": wden,
                                  "frames_k_pair": kf, "frames_mixed_pair": mf,
                                  "new4_scale": nw,
                                  "new_loss_unscaled": round(float(src_loss["new"]), 4),
                                  "new_loss_scaled": round(float(new_scaled), 4),
                                  "pair_loss_unscaled": round(float(src_loss["pair"]), 4),
                                  "pair_loss_scaled": round(float(pair_scaled), 4),
                                  "loss": round(losses[-1], 4),
                                  "grad_norm_by_source": {k: round(v, 2) for k, v in gn.items()},
                                  "pair_grad_cosine": {k: round(v, 4) for k, v in pair_cos.items()},
                                  "grad_total_before_clip": round(pre, 2),
                                  "clip_ratio": round(clip_ratio, 6),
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
                            "arm": "new4x0.25", "speaker": args.speaker, "seed": args.seed,
                            "init": cfg["init"], "init_sha256": cfg["init_sha256"],
                            "pipeline_hash": pipe["param_hash"],
                            "new4_scale": nw, "config_sha256": sha_file(args.config),
                            "weight_sha256": T.weight_sha(net)}, ck)
                print(json.dumps({"ckpt": str(ck), "step": step}), flush=True)
    summary = {"run_id": run_id, "speaker": args.speaker, "seed": args.seed,
               "steps": args.steps, "new4_scale": float(args.new_weight),
               "init_sha256": cfg["init_sha256"], "config_sha256": sha_file(args.config),
               "frames_total": frames_tot, "loss_first": round(losses[0], 4),
               "loss_last": round(losses[-1], 4),
               "grad_mean": {k: round(float(np.mean(v)), 2) for k, v in gsrc.items()},
               "weight_sha256_final": T.weight_sha(net), "wall_s": round(time.time() - t0, 1),
               "log": str(logf)}
    (HERE / f"TRAIN23_{run_id}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                                 encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("run_id", "new4_scale", "frames_total", "loss_last")},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
