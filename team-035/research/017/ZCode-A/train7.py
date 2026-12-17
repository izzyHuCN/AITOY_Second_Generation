"""017 ZCode-A · fixed-budget substitution experiment.

Control  : 015's five-times mixed recipe (9 old + 8 synthetic + 4 new takes = 21 slots).
Experiment: same stream, but 2 of the 9 old slots (the last two, deterministic) are
replaced by qualified short public sentences from 016_总控验收/public.csv; the other 7 old
slots, all 8 synthetic slots and the 4 new-take slots stay in the same order. The replaced
old ids are written per step, so the run is auditable as a budget-neutral substitution.

  python train7.py --plan exp_1401.jsonl --arm public --run-id p1401 --seed 1401
  python train7.py --plan ../../../014_总控验收/clean_1401.jsonl --arm control --run-id k1401 --seed 1401

Per-step log: ordered samples with PCM sha256, weight sha256, per-source gradients, frames.
"""
import argparse
import csv
import hashlib
import json
import random
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
V5 = D / "015" / "ZCode-A" / "trainpkg_v5"
for _p in (str(V5), str(D / "zcode-asr-007"), str(D / "zcode-gpu-006"), str(D / "zcode-gpu-005")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import loader5  # noqa: E402
import ctcscore  # noqa: E402
import model2 as M  # noqa: E402

R16 = D / "016_总控验收"
ACC14 = D / "014_总控验收"
ACC13 = D / "013_总控验收"
S_ROOT = D.parents[4]


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def weight_sha(model):
    h = hashlib.sha256()
    sd = model.state_dict()
    for k in sorted(sd):
        h.update(k.encode()); h.update(sd[k].detach().cpu().numpy().tobytes())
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
    ap.add_argument("--arm", required=True, choices=("control", "public"))
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--steps", type=int, default=200)
    ap.add_argument("--init", default=str(D / "zcode-training-010" / "runs" / "ctc9_X1.pt"))
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--cache-dir", default=None)
    ap.add_argument("--out", default=str(HERE / "runs"))
    args = ap.parse_args()

    logf = HERE / "logs" / f"{args.run_id}.jsonl"
    if logf.exists():
        raise SystemExit(f"run_id already used: {args.run_id}")
    torch.set_num_threads(max(1, args.threads))
    random.seed(args.seed); np.random.seed(args.seed % (2 ** 32)); torch.manual_seed(args.seed)

    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    ld = loader5.CleanLoader(pipe, args.cache_dir)
    old, syn, new = ld.target_old(), ld.synth_old(), ld.new200()
    d40 = ACC14 / "留出40对照.csv"
    if not d40.exists():
        d40 = ACC13 / "留出40对照.csv"
    diag40 = {r["题号"] for r in csv.DictReader(d40.open(encoding="utf-8-sig"))}
    plan = [json.loads(l) for l in Path(args.plan).read_text(encoding="utf-8").splitlines()]

    pool = json.loads((HERE / "POOL_017.json").read_text(encoding="utf-8")) if args.arm == "public" else {"rows": []}
    pub = {r["sample_id"]: {"id": r["sample_id"], "text": r["text"],
                            "wav": str((S_ROOT / r["wav"]) if not Path(r["wav"]).is_absolute() else r["wav"]),
                            "pcm": r["pcm_sha256"], "hash_kind": "pcm"} for r in pool["rows"]}
    if args.arm == "public" and not pub:
        raise SystemExit("public arm needs POOL_017.json")

    device = torch.device(args.device)
    net = M.build("x1_109k")
    sha_file_init = sha_file(args.init)
    M.load_init(net, args.init, device)
    net.to(device)
    params = list(net.parameters())
    opt = torch.optim.AdamW(params, lr=args.lr)

    losses, frames_tot = [], 0
    gsrc = defaultdict(list)
    t0 = time.time()
    Path(args.out).mkdir(parents=True, exist_ok=True)
    with logf.open("x", encoding="utf-8") as log:
        log.write(json.dumps({"event": "start", "run_id": args.run_id, "arm": args.arm,
                              "seed": args.seed, "plan": str(args.plan),
                              "plan_sha256": sha_file(args.plan), "init_sha256": sha_file_init,
                              "pipeline_hash": pipe["param_hash"],
                              "watch": "no blind test used; OOS-50 is development only"},
                             ensure_ascii=False) + "\n")
        for step in range(1, min(args.steps, len(plan)) + 1):
            s = plan[step - 1]
            if args.arm == "control":
                groups = {"old": [old[v] for v in s["old9"]],
                          "synth": [syn[sid] for sid in s["synth8"]],
                          "pair": [new[v] for v in s["pair4"]]}
                replaced = []
            else:
                groups = {"old": [old[v] for v in s["old7"]],
                          "public": [pub[sid] for sid in s["public2"]],
                          "synth": [syn[sid] for sid in s["synth8"]],
                          "pair": [new[v] for v in s["pair4"]]}
                replaced = s["old_replaced"]
            src_loss, frames = {}, {}
            for kind, rs in groups.items():
                l, fr = source_loss(net, rs, ld, device)
                if l is None:
                    raise SystemExit(f"step {step}: {kind} not trainable")
                src_loss[kind], frames[kind] = l, fr
            gn = {k: gnorm(v, params) for k, v in src_loss.items()}
            total = sum(src_loss.values())
            opt.zero_grad(set_to_none=True); total.backward()
            gclip = torch.nn.utils.clip_grad_norm_(params, 5.0); opt.step()
            losses.append(float(total.detach())); frames_tot += sum(frames.values())
            for k in gn:
                gsrc[k].append(gn[k])
            log.write(json.dumps({"event": "step", "step": step, "loss": round(losses[-1], 4),
                                  "grad_clip": round(float(gclip), 2),
                                  "grad_by_source": {k: round(v, 2) for k, v in gn.items()},
                                  "frames_by_source": frames,
                                  "replaced_old": replaced,
                                  "ordered_samples": [{"kind": k, "id": r["id"],
                                                       "pcm_sha256": ld.verify(r), "path": r["wav"]}
                                                      for k in groups for r in groups[k]],
                                  "weight_sha256": weight_sha(net)}, ensure_ascii=False) + "\n")
            log.flush()
            if step in (50, 100, 200) or step == min(args.steps, len(plan)):
                ck = Path(args.out) / f"{args.run_id}_s{step}.pt"
                torch.save({"model": net.state_dict(), "cfg": net.config(),
                            "strides": net.config()["strides"], "vocab": ctcscore.VOCAB,
                            "params": net.config()["params"], "steps": step, "run_id": args.run_id,
                            "arm": args.arm, "seed": args.seed, "init": args.init,
                            "init_sha256": sha_file_init, "plan": str(args.plan),
                            "plan_sha256": sha_file(args.plan),
                            "pipeline_hash": pipe["param_hash"],
                            "loader_version": loader5.LOADER_VERSION,
                            "weight_sha256": weight_sha(net)}, ck)
                print(json.dumps({"ckpt": str(ck), "step": step}), flush=True)
    summary = {"run_id": args.run_id, "arm": args.arm, "seed": args.seed,
               "steps": min(args.steps, len(plan)), "plan_sha256": sha_file(args.plan),
               "init_sha256": sha_file_init, "frames_total": frames_tot,
               "loss_first": round(losses[0], 4), "loss_last": round(losses[-1], 4),
               "grad_first": {k: round(v[0], 2) for k, v in gsrc.items()},
               "grad_last": {k: round(v[-1], 2) for k, v in gsrc.items()},
               "wall_s": round(time.time() - t0, 1), "weight_sha256_final": weight_sha(net),
               "replaced_old_visits": sum(len(x.get("old_replaced", [])) for x in plan[:args.steps]),
               "log": str(logf)}
    (HERE / f"TRAIN7_{args.run_id}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                                     encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("run_id", "arm", "frames_total", "loss_last",
                                              "replaced_old_visits")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
