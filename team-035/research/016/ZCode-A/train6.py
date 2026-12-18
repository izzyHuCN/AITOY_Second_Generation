"""016 ZCode-A · mixed-pair arm (2 old + 2 new per step) and its evaluation.

Same entry as 015 (imports loader5/model2, X1 init, lr 1e-4, 200 steps, 9 old + 8 synth),
but each step's four pair slots are split 2 old / 2 new by the mixed plan, so every one
of the 160 new takes appears 2 or 3 times instead of 5.

  python train6.py --plan mixed_1401.jsonl --run-id m1401 --seed 1401 --steps 200

Logs per step: ordered PCM sha256 per sample, weight sha256, grad per source, frames.
Checkpoints carry run_id / init sha / plan sha / parent run, and refuse to resume across
a different loader version or plan.
"""
import argparse
import hashlib
import json
import random
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

HERE = Path(__file__).resolve().parent
Z = HERE.parent
D = Z.parents[0]
V5 = D / "015" / "ZCode-A" / "trainpkg_v5"
for _p in (str(V5), str(D / "zcode-asr-007"), str(D / "zcode-gpu-006"), str(D / "zcode-gpu-005")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import loader5  # noqa: E402
import ctcscore  # noqa: E402
import model2 as M  # noqa: E402

ACCEPT14 = D / "014_总控验收"
ACCEPT13 = D / "013_总控验收"


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def weight_sha(model):
    h = hashlib.sha256()
    sd = model.state_dict()
    for k in sorted(sd):
        h.update(k.encode())
        h.update(sd[k].detach().cpu().numpy().tobytes())
    return h.hexdigest()


def conv_len(n, s1=2, s2=1):
    n = (n + s1 - 1) // s1 if s1 > 1 else n
    return (n + s2 - 1) // s2 if s2 > 1 else n


def source_loss(model, rows, ld, device):
    feats = []
    for r in rows:
        f = ld.feat(r, r["id"])
        lab = ctcscore.encode(r["text"])
        if not lab:
            continue
        T = int(f.shape[0])
        if conv_len(T) < len(lab) + ctcscore.label_repeats(lab):
            continue
        feats.append((f, lab, T))
    if not feats:
        return None, 0
    Tmax = max(k[2] for k in feats)
    x = torch.zeros(len(feats), 40, Tmax)
    for j, (f, _l, T) in enumerate(feats):
        x[j, :, :T] = f.transpose(0, 1)
    lens = [k[2] for k in feats]
    logits = model(x.to(device), lengths=lens)
    total, frames = 0.0, 0
    for j, (_f, lab, T) in enumerate(feats):
        L = conv_len(T)
        lp = logits[j, :L].log_softmax(-1).unsqueeze(1)
        total = total + F.ctc_loss(lp, torch.tensor([lab], device=device), torch.tensor([L]),
                                   torch.tensor([len(lab)]), blank=0, reduction="sum", zero_infinity=False)
        frames += L
    return total, frames


def gnorm(loss, params):
    if loss is None:
        return 0.0
    gs = torch.autograd.grad(loss, params, retain_graph=True, allow_unused=True)
    return float(torch.sqrt(sum((g.pow(2).sum() for g in gs if g is not None), torch.tensor(0.0))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--steps", type=int, default=200)
    ap.add_argument("--init", default=str(D / "zcode-training-010" / "runs" / "ctc9_X1.pt"))
    ap.add_argument("--parent-run", default=None)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--cache-dir", default=None)
    ap.add_argument("--out", default=str(HERE / "runs"))
    ap.add_argument("--resume", default=None)
    args = ap.parse_args()

    logf = HERE / "logs" / f"{args.run_id}.jsonl"
    if logf.exists() and not args.resume:
        raise SystemExit(f"run_id already used: {args.run_id}")
    torch.set_num_threads(max(1, args.threads))
    random.seed(args.seed)
    np.random.seed(args.seed % (2 ** 32))
    torch.manual_seed(args.seed)

    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    ld = loader5.CleanLoader(pipe, args.cache_dir)
    old, syn, new = ld.target_old(), ld.synth_old(), ld.new200()
    d40 = ACCEPT14 / "留出40对照.csv"
    if not d40.exists():
        d40 = ACCEPT13 / "留出40对照.csv"
    diag40 = {r["题号"] for r in __import__("csv").DictReader(d40.open(encoding="utf-8-sig"))}
    train160 = set(new) - diag40
    plan = [json.loads(l) for l in Path(args.plan).read_text(encoding="utf-8-sig").splitlines()]
    if args.steps > len(plan):
        raise SystemExit("steps > plan length")

    # plan sanity: 2 old + 2 new per step, new per V 2-3, no diag40
    newc = Counter(v for s in plan[:args.steps] for v in s["pair4_new"])
    assert all(len(s["pair4_old"]) == 2 and len(s["pair4_new"]) == 2 for s in plan[:args.steps])
    if args.steps >= len(plan):
        assert all(2 <= newc.get(v, 0) <= 3 for v in train160), "new-visit quota broken"
    assert not (set(newc) & diag40)

    device = torch.device(args.device)
    net = M.build("x1_109k")
    init_sha = sha_file(args.init)
    M.load_init(net, args.init, device)
    net.to(device)
    params = list(net.parameters())
    opt = torch.optim.AdamW(params, lr=args.lr)
    start_step = 0
    if args.resume:
        ck = torch.load(args.resume, map_location=device, weights_only=False)
        if ck.get("loader_version") != loader5.LOADER_VERSION:
            raise SystemExit("resume refused: loader version changed")
        if ck.get("plan_sha256") != sha_file(args.plan):
            raise SystemExit("resume refused: plan changed")
        net.load_state_dict(ck["model"]); opt.load_state_dict(ck["opt"])
        start_step = int(ck.get("steps", 0))

    losses, frames_tot, gsrc = [], 0, {"old": [], "synth": [], "pair_old": [], "pair_new": []}
    t0 = time.time()
    Path(args.out).mkdir(parents=True, exist_ok=True)
    mode = "a" if args.resume else "x"
    with logf.open(mode, encoding="utf-8") as log:
        log.write(json.dumps({"event": "start", "run_id": args.run_id, "seed": args.seed,
                              "plan": str(args.plan), "plan_sha256": sha_file(args.plan),
                              "init": args.init, "init_sha256": init_sha,
                              "parent_run": args.parent_run, "loader_version": loader5.LOADER_VERSION,
                              "pipeline_hash": pipe["param_hash"],
                              "weight_sha256_at_start": weight_sha(net)}, ensure_ascii=False) + "\n")
        for step in range(start_step + 1, args.steps + 1):
            s = plan[step - 1]
            groups = {"old": [old[v] for v in s["old9"]],
                      "synth": [syn[sid] for sid in s["synth8"]],
                      "pair_old": [old[v] for v in s["pair4_old"]],
                      "pair_new": [new[v] for v in s["pair4_new"]]}
            src_loss, frames = {}, {}
            for kind, rs in groups.items():
                l, fr = source_loss(net, rs, ld, device)
                if l is None:
                    raise SystemExit(f"step {step}: {kind} has no trainable row")
                src_loss[kind], frames[kind] = l, fr
            gn = {k: gnorm(v, params) for k, v in src_loss.items()}
            total = sum(src_loss.values())
            opt.zero_grad(set_to_none=True)
            total.backward()
            gclip = torch.nn.utils.clip_grad_norm_(params, 5.0)
            opt.step()
            losses.append(float(total.detach()))
            frames_tot += sum(frames.values())
            for k in gn:
                gsrc[k].append(gn[k])
            log.write(json.dumps({"event": "step", "step": step, "loss": round(losses[-1], 4),
                                  "grad_clip": round(float(gclip), 2),
                                  "grad_by_source": {k: round(v, 2) for k, v in gn.items()},
                                  "frames_by_source": frames,
                                  "ordered_samples": [
                                      {"kind": k, "id": r["id"], "pcm_sha256": ld.verify(r), "path": r["wav"]}
                                      for k in ("old", "synth", "pair_old", "pair_new") for r in groups[k]],
                                  "weight_sha256": weight_sha(net)}, ensure_ascii=False) + "\n")
            log.flush()
            if step in (50, 100, 200) or step == args.steps:
                ck = Path(args.out) / f"{args.run_id}_s{step}.pt"
                torch.save({"model": net.state_dict(), "cfg": net.config(),
                            "strides": net.config()["strides"], "vocab": ctcscore.VOCAB,
                            "params": net.config()["params"], "steps": step, "run_id": args.run_id,
                            "seed": args.seed, "parent_run": args.parent_run, "init": args.init,
                            "init_sha256": init_sha, "plan": str(args.plan),
                            "plan_sha256": sha_file(args.plan), "pipeline_hash": pipe["param_hash"],
                            "loader_version": loader5.LOADER_VERSION,
                            "weight_sha256": weight_sha(net)}, ck)
                print(json.dumps({"ckpt": str(ck), "step": step}), flush=True)

    summary = {"run_id": args.run_id, "seed": args.seed, "steps": args.steps,
               "plan": str(args.plan), "plan_sha256": sha_file(args.plan),
               "init_sha256": init_sha, "parent_run": args.parent_run,
               "pair_old_visits": sum(len(x["pair4_old"]) for x in plan[:args.steps]),
               "pair_new_visits": sum(len(x["pair4_new"]) for x in plan[:args.steps]),
               "new_per_v": dict(Counter(newc.values())),
               "frames_by_source": {k: int(sum(v)) for k, v in
                                    {"_": [0]}.items()} if False else None,
               "frames_total": frames_tot,
               "loss_first": round(losses[0], 4), "loss_last": round(losses[-1], 4),
               "grad_first": {k: round(v[0], 2) for k, v in gsrc.items()},
               "grad_last": {k: round(v[-1], 2) for k, v in gsrc.items()},
               "wall_s": round(time.time() - t0, 1), "weight_sha256_final": weight_sha(net),
               "loader_version": loader5.LOADER_VERSION, "log": str(logf)}
    (HERE / f"TRAIN6_{args.run_id}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                                     encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("run_id", "pair_old_visits", "pair_new_visits",
                                              "frames_total", "loss_last")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
