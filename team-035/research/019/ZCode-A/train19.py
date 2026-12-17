"""019 ZCode-A · frame-weighted paired-loss rerun of the four final2 arms.

The four plans and step order are the 018 final2 plans, unchanged. Only the paired
group's loss is multiplied by a per-step weight:

    weight(arm) = min(synth_frames, real_frames) / arm_pair_frames

k_weight = 1.0 for every step in R/weights.csv (synthetic pair group is the shorter
one); p_weight is 0.295-0.857. No audio is cut, padded or resampled; no extra sample
is drawn.
"""
import argparse
import csv
import hashlib
import io
import json
import random
import sys
import time
import wave
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
A = D / "018" / "ZCode-A"
R = D / "018_总控验收"
V5 = D / "015" / "ZCode-A" / "trainpkg_v5"
for _p in (str(V5), str(D / "zcode-asr-007"), str(D / "zcode-gpu-006"), str(D / "zcode-gpu-005")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import loader5  # noqa: E402
import ctcscore  # noqa: E402
import model2 as M  # noqa: E402

WEIGHTS = R / "weights.csv"
WEIGHTS_SHA = "51c0cb414e5b7e35b318235da96008dfaf8572f0b855bc0954aab3ac3423a02a"
ACC14 = D / "014_总控验收"
ACC13 = D / "013_总控验收"
SRC = Path("<USER_HOME>/Documents/xwechat_files/[removed]/msg/file/2026-12")
OUTER_MEMBER = {"S02": "录音/02/33f6e39befa9-5-S02.zip", "S03": "录音/03/33f6e39befa9-5-S03.zip"}


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def pcm_sha_bytes(b):
    with wave.open(io.BytesIO(b)) as w:
        return hashlib.sha256(w.readframes(w.getnframes())).hexdigest()


def jsonl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8-sig").splitlines() if l.strip()]


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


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


def grad_vec(loss, params):
    if loss is None:
        return None
    gs = torch.autograd.grad(loss, params, retain_graph=True, allow_unused=True)
    return torch.cat([(g.reshape(-1) if g is not None else torch.zeros(p.numel()))
                      for g, p in zip(gs, params)])


def norm(v):
    return float(v.norm()) if v is not None else 0.0


def cosine(a, b):
    if a is None or b is None:
        return 0.0
    na, nb = float(a.norm()), float(b.norm())
    if na == 0 or nb == 0:
        return 0.0
    return float(torch.dot(a, b) / (na * nb))


def local_pool():
    rows = jsonl(D / "016_总控验收" / "local_train.jsonl")
    out = {}
    for r in rows:
        rid = f"{r['V']}__{r['speaker'].replace('libritts_r-', '')}__{r['mode']}"
        out[rid] = {"id": rid, "text": r["text"], "wav": r["audio_path"],
                    "file_sha256": r["sha256"], "hash_kind": "file"}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--arm", required=True, choices=("control", "exp"))
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--steps", type=int, default=200)
    ap.add_argument("--init", default=str(D / "zcode-training-010" / "runs" / "ctc9_X1.pt"))
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--cache-dir", default=None)
    ap.add_argument("--weights", default=str(WEIGHTS))
    ap.add_argument("--real-dir", default=str(A / "data" / "real_wav2_1401"))
    ap.add_argument("--out", default=str(HERE / "runs"))
    args = ap.parse_args()

    logf = HERE / "logs" / f"{args.run_id}.jsonl"
    if logf.exists():
        raise SystemExit(f"run_id already used: {args.run_id}")
    if sha_file(args.weights) != WEIGHTS_SHA:
        raise SystemExit("weights.csv hash mismatch")
    wmap = {(int(r["seed"]), int(r["step"])): r for r in csvrows(args.weights)}
    torch.set_num_threads(max(1, args.threads))
    random.seed(args.seed); np.random.seed(args.seed % (2 ** 32)); torch.manual_seed(args.seed)

    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    ld = loader5.CleanLoader(pipe, args.cache_dir)
    old, new = ld.target_old(), ld.new200()
    local = local_pool()
    plan = jsonl(args.plan)
    for st in plan[:args.steps]:
        assert len(st["old9"]) + len(st["synth6"]) + len(st["pair2"]) + len(st["new4"]) == 21

    # real recordings: use the already verified 018 extraction
    zips = {"S01": zipfile.ZipFile(SRC / "33f6e39befa9-5-S01.zip")}
    outer = zipfile.ZipFile(SRC / "录音.zip")
    for sp in ("S02", "S03"):
        zips[sp] = zipfile.ZipFile(io.BytesIO(outer.read(OUTER_MEMBER[sp])))

    device = torch.device(args.device)
    net = M.build("x1_109k")
    init_sha = sha_file(args.init)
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
                              "plan_sha256": sha_file(args.plan), "init_sha256": init_sha,
                              "pipeline_hash": pipe["param_hash"], "positions": 21,
                              "weights": str(args.weights), "weights_sha256": WEIGHTS_SHA,
                              "watch": "loss-frame weighting only; no audio truncation/padding/resampling"},
                             ensure_ascii=False) + "\n")
        for step in range(1, min(args.steps, len(plan)) + 1):
            s = plan[step - 1]
            w = wmap.get((args.seed, step))
            if not w:
                raise SystemExit(f"weights.csv missing seed {args.seed} step {step}")
            groups = {
                "old": [old[v] for v in s["old9"]],
                "synth": [local[sid] for sid in s["synth6"]],
                "pair": [],
                "new": [new[v] for v in s["new4"]],
            }
            pair_pcm = []
            for r in s["pair_rows"]:
                if args.arm == "control":
                    groups["pair"].append({"id": r["id"], "text": r["text"], "wav": r["wav"],
                                           "file_sha256": r["file_sha256"], "hash_kind": "file",
                                           "pcm": r["pcm_sha256"]})
                    pair_pcm.append(pcm_sha_bytes(Path(r["wav"]).read_bytes()))
                else:
                    sp, fn = r["member"].split(":", 1)
                    raw = zips[sp].read(fn)
                    if sha_bytes(raw) != r["file_sha256"] or pcm_sha_bytes(raw) != r["pcm_sha256"]:
                        raise SystemExit(f"real member mismatch {r['V']}")
                    tmp = Path(args.real_dir) / f"{r['V']}_{sp}.wav"
                    tmp.parent.mkdir(parents=True, exist_ok=True)
                    if not tmp.exists() or sha_file(tmp) != r["file_sha256"]:
                        tmp.write_bytes(raw)
                    groups["pair"].append({"id": r["V"], "text": r["text"], "wav": str(tmp),
                                           "file_sha256": r["file_sha256"], "hash_kind": "file",
                                           "pcm": r["pcm_sha256"]})
                    pair_pcm.append(r["pcm_sha256"])
            expected_pcm = w["k_pcm"] if args.arm == "control" else w["p_pcm"]
            if "|".join(pair_pcm) != expected_pcm:
                raise SystemExit(f"seed {args.seed} step {step}: pair PCM order mismatch")
            src_loss, frames = {}, {}
            for kind, rs in groups.items():
                l, fr = source_loss(net, rs, ld, device)
                if l is None:
                    raise SystemExit(f"seed {args.seed} step {step}: {kind} not trainable")
                src_loss[kind], frames[kind] = l, fr
            exp_frames = int(w["synth_frames"] if args.arm == "control" else w["real_frames"])
            if frames["pair"] != exp_frames:
                raise SystemExit(f"seed {args.seed} step {step}: pair frames {frames['pair']} != {exp_frames}")
            pw = float(w["k_weight"] if args.arm == "control" else w["p_weight"])
            # weight 1.0 must not introduce an extra Mul node: this keeps the control
            # arm on exactly the 018 final2 graph.
            pair_scaled = src_loss["pair"] if pw == 1.0 else src_loss["pair"] * pw
            total = src_loss["old"] + src_loss["synth"] + pair_scaled + src_loss["new"]
            gv = {"old": grad_vec(src_loss["old"], params),
                  "synth": grad_vec(src_loss["synth"], params),
                  "pair": grad_vec(pair_scaled, params),
                  "new": grad_vec(src_loss["new"], params)}
            gn = {k: norm(v) for k, v in gv.items()}
            pair_cos = {k: cosine(gv["pair"], gv[k]) for k in ("old", "synth", "new")}
            total = total  # keep autograd graph
            opt.zero_grad(set_to_none=True)
            total.backward()
            pre = float(torch.nn.utils.clip_grad_norm_(params, 5.0))
            post = float(torch.sqrt(sum((p.grad.pow(2).sum() for p in params if p.grad is not None),
                                        torch.tensor(0.0))))
            opt.step()
            losses.append(float(total.detach())); frames_tot += sum(frames.values())
            for k in gn:
                gsrc[k].append(gn[k])
            log.write(json.dumps({"event": "step", "step": step,
                                  "pair_weight": round(pw, 6),
                                  "pair_loss_unscaled": round(float(src_loss["pair"]), 4),
                                  "pair_loss_scaled": round(float(pair_scaled), 4),
                                  "loss": round(losses[-1], 4),
                                  "grad_norm_by_source": {k: round(v, 2) for k, v in gn.items()},
                                  "pair_grad_cosine": {k: round(v, 4) for k, v in pair_cos.items()},
                                  "clip_before": round(pre, 2), "clip_after": round(post, 2),
                                  "frames_by_source": frames,
                                  "ordered_pair_pcm": pair_pcm,
                                  "ordered_samples": [{"kind": k, "id": r["id"],
                                                       "pcm_sha256": ld.verify(r), "path": r["wav"]}
                                                      for k in groups for r in groups[k]],
                                  "weight_sha256": weight_sha(net)}, ensure_ascii=False) + "\n")
            log.flush()
            if step in (20, 50, 100, 200) or step == min(args.steps, len(plan)):
                ck = Path(args.out) / f"{args.run_id}_s{step}.pt"
                torch.save({"model": net.state_dict(), "cfg": net.config(),
                            "strides": net.config()["strides"], "vocab": ctcscore.VOCAB,
                            "params": net.config()["params"], "steps": step, "run_id": args.run_id,
                            "arm": args.arm, "seed": args.seed, "init": args.init,
                            "init_sha256": init_sha, "plan": str(args.plan),
                            "plan_sha256": sha_file(args.plan),
                            "pipeline_hash": pipe["param_hash"],
                            "weights_sha256": WEIGHTS_SHA,
                            "loader_version": loader5.LOADER_VERSION,
                            "weight_sha256": weight_sha(net)}, ck)
                print(json.dumps({"ckpt": str(ck), "step": step}), flush=True)
    summary = {"run_id": args.run_id, "arm": args.arm, "seed": args.seed,
               "steps": min(args.steps, len(plan)), "plan_sha256": sha_file(args.plan),
               "init_sha256": init_sha, "weights_sha256": WEIGHTS_SHA,
               "frames_total": frames_tot,
               "loss_first": round(losses[0], 4), "loss_last": round(losses[-1], 4),
               "grad_mean": {k: round(float(np.mean(v)), 2) for k, v in gsrc.items()},
               "wall_s": round(time.time() - t0, 1), "weight_sha256_final": weight_sha(net),
               "log": str(logf)}
    (HERE / f"TRAIN19_{args.run_id}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                                      encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("run_id", "arm", "frames_total", "loss_last")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
