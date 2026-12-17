"""022 ZCode-A · leave-one-speaker-out fold trainer.

For each fold (held-out speaker S01/S02/S03, seed 1401/1402):
  * starts from 010-X1 (same init as 020, never from p400);
  * 400 steps; 19 common slots in the exact order of C/cached/redo/p{seed}.jsonl;
  * the two pair slots follow Q/{speaker}_{seed}.csv: use P (020 redo p log real
    recording) or K (020 k log synthetic same-V row);
  * pair loss is multiplied by min(K_frames, mixed_frames) / mixed_frames, where both
    frame counts are recomputed from the frozen P7 features of this step;
  * no audio is cut, padded or resampled; every position must be trainable.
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
Q = D / "021_总控验收"
C = D / "020" / "Codex"
A18 = D / "018" / "ZCode-A"
V5 = D / "015" / "ZCode-A" / "trainpkg_v5"
for _p in (str(V5), str(D / "zcode-asr-007"), str(D / "zcode-gpu-006"), str(D / "zcode-gpu-005")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import loader5  # noqa: E402
import ctcscore  # noqa: E402
import model2 as M  # noqa: E402

X1 = D / "zcode-training-010" / "runs" / "ctc9_X1.pt"
X1_SHA = "b5c0d286f520a5b5db2a4144cf6383e3cbb4e09fc1beb293f2d07fe22822fb82"
SRC = Path("<USER_HOME>/Documents/xwechat_files/[removed]/msg/file/2026-12")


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


def local_pool():
    rows = jsonl(D / "016_总控验收" / "local_train.jsonl")
    out = {}
    for r in rows:
        rid = f"{r['V']}__{r['speaker'].replace('libritts_r-', '')}__{r['mode']}"
        out[rid] = {"id": rid, "text": r["text"], "wav": r["audio_path"],
                    "file_sha256": r["sha256"], "hash_kind": "file", "pcm": r["pcm_sha256"]}
    return out


def feat_of(r, ld):
    key = r.get("pcm") or r.get("file_sha256") or str(r["wav"])
    if key not in ld.memos:
        ld.memos[key] = ld.feat(r, r["id"]).half().float()
    return ld.memos[key]


def source_loss(model, rows, ld, device):
    feats = []
    for r in rows:
        f = feat_of(r, ld)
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


def build_fold(speaker, seed, steps, old, new, local):
    """Build 400 step streams: 21 ordered rows each, plus per-step weight data."""
    plan_e = jsonl(A18 / f"plan_exp_{seed}_v2.jsonl")
    plan_c = jsonl(A18 / f"plan_control_{seed}_v2.jsonl")
    assert len(plan_e) == len(plan_c) == 200
    P = [r for r in jsonl(C / "cached" / "redo" / f"p{seed}.jsonl") if r.get("event") == "step"]
    K = [r for r in jsonl(C / "cached" / "logs" / f"k{seed}.jsonl") if r.get("event") == "step"]
    assert len(P) == len(K) == 400
    fold = {}
    for r in csvrows(Q / f"{speaker}_{seed}.csv"):
        fold[(int(r["step"]), int(r["slot_0based"]))] = r
    real_dir = A18 / "data" / f"real_wav2_{seed}"
    pairs_final = {r["V"]: r for r in jsonl(A18 / "pairs_final_018.jsonl")}

    streams = []
    for step in range(1, steps + 1):
        base = (step - 1) % 200
        pe, pc = plan_e[base], plan_c[base]
        if steps <= 200:
            # for the 20-step S04 check compare against the same 018 plan step
            pass
        if pe["pair2"] != pc["pair2"]:
            raise SystemExit(f"plan pair V mismatch step {step}")
        plog, klog = P[step - 1]["ordered_samples"], K[step - 1]["ordered_samples"]
        if [i for i, x in enumerate(plog) if x["kind"] == "pair"] != [15, 16]:
            raise SystemExit(f"pair slots moved at step {step}")
        # common slots: resolve by id from the 018 pools, verify PCM against P log
        rows = [None] * 21
        for slot, x in enumerate(plog):
            if slot in (15, 16):
                continue
            if x["kind"] == "old":
                r = old[x["id"]]
            elif x["kind"] == "synth":
                r = local[x["id"]]
            elif x["kind"] == "new":
                r = new[x["id"]]
            else:
                raise SystemExit(f"unexpected common kind {x['kind']} step {step}")
            if ld_pcm(r) != x["pcm_sha256"]:
                raise SystemExit(f"common PCM mismatch step {step} slot {slot} {x['id']}")
            rows[slot] = r
        # pair slots: follow the fold table
        pair_rows, pair_meta = [], []
        for k, slot in enumerate((15, 16)):
            fr = fold[(step, slot)]
            V, use, pcm = fr["V"], fr["use"], fr["pcm_sha256"]
            pr, kr = plog[slot], klog[slot]
            if pr["id"] != V or kr["id"].split("__")[0] != V:
                raise SystemExit(f"fold V mismatch step {step} slot {slot}")
            if use == "P":
                if pcm != pr["pcm_sha256"]:
                    raise SystemExit(f"fold P PCM mismatch step {step} slot {slot}")
                meta = pairs_final[V]
                # pair index k corresponds to V; resolve member from exp plan row
                er = pe["pair_rows"]
                match = [x for x in er if x["V"] == V]
                if len(match) != 1:
                    raise SystemExit(f"exp plan pair row missing {V}")
                er = match[0]
                sp, fn = er["member"].split(":", 1)
                tmp = real_dir / f"{V}_{sp}.wav"
                if not tmp.exists() or sha_file(tmp) != er["file_sha256"] or pcm_sha_bytes(tmp.read_bytes()) != pcm:
                    raise SystemExit(f"frozen real audio mismatch {V}")
                r = {"id": V, "text": er["text"], "wav": str(tmp),
                     "file_sha256": er["file_sha256"], "hash_kind": "file", "pcm": pcm}
            elif use == "K":
                if pcm != kr["pcm_sha256"]:
                    raise SystemExit(f"fold K PCM mismatch step {step} slot {slot}")
                cr = pc["pair_rows"]
                match = [x for x in cr if x["V"] == V]
                if len(match) != 1:
                    raise SystemExit(f"control plan pair row missing {V}")
                cr = match[0]
                r = local[cr["id"]]
                if r.get("pcm") != pcm or cr["file_sha256"] != r["file_sha256"]:
                    raise SystemExit(f"K synth row mismatch {V} step {step}")
            else:
                raise SystemExit(f"bad use {use}")
            rows[slot] = r
            pair_rows.append(r)
            pair_meta.append({"V": V, "use": use, "pcm": pcm})
        krows = [local[cr["id"]] for cr in pc["pair_rows"]]
        if [r["pcm"] for r in krows] != [klog[15]["pcm_sha256"], klog[16]["pcm_sha256"]]:
            raise SystemExit(f"K log pair order mismatch step {step}")
        streams.append({"step": step, "rows": rows,
                        "old": rows[:9], "synth": rows[9:15],
                        "pair": pair_rows, "new": rows[17:21],
                        "krows": krows,
                        "pair_meta": pair_meta})
    return streams


def ld_pcm(r):
    return r["pcm"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--speaker", required=True, choices=("S01", "S02", "S03", "S04"))
    ap.add_argument("--seed", type=int, required=True, choices=(1401, 1402))
    ap.add_argument("--steps", type=int, default=400)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--init", default=str(X1))
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--out", default=str(HERE / "runs"))
    args = ap.parse_args()
    run_id = args.run_id or f"{args.speaker}_{args.seed}"
    logf = HERE / "logs" / f"{run_id}.jsonl"
    if logf.exists():
        raise SystemExit(f"run_id already used: {run_id}")
    if sha_file(args.init) != X1_SHA:
        raise SystemExit("init must be the 010-X1 checkpoint")
    torch.set_num_threads(max(1, args.threads))
    random.seed(args.seed); np.random.seed(args.seed % (2 ** 32)); torch.manual_seed(args.seed)

    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    ld = loader5.CleanLoader(pipe)
    ld.memos = {}
    old, new = ld.target_old(), ld.new200()
    local = local_pool()
    streams = build_fold(args.speaker, args.seed, args.steps, old, new, local)

    device = torch.device(args.device)
    net = M.build("x1_109k")
    M.load_init(net, args.init, device)
    net.to(device)
    params = list(net.parameters())
    opt = torch.optim.AdamW(params, lr=args.lr)

    losses, frames_tot = [], 0
    gsrc = defaultdict(list)
    t0 = time.time()
    Path(args.out).mkdir(parents=True, exist_ok=True)
    with logf.open("x", encoding="utf-8") as log:
        log.write(json.dumps({"event": "start", "run_id": run_id, "fold": f"{args.speaker}_{args.seed}",
                              "heldout": args.speaker, "seed": args.seed,
                              "init": args.init, "init_sha256": sha_file(args.init),
                              "steps": args.steps, "lr": args.lr,
                              "pipeline_hash": pipe["param_hash"], "positions": 21,
                              "watch": "leave-one-speaker-out; only pair loss frame weighted"},
                             ensure_ascii=False) + "\n")
        for s in streams:
            step = s["step"]
            kf = sum(conv_len(int(feat_of(r, ld).shape[0])) for r in s["krows"])
            mf = sum(conv_len(int(feat_of(r, ld).shape[0])) for r in s["pair"])
            wnum, wden = min(kf, mf), mf
            pw = wnum / wden
            src_loss, frames = {}, {}
            for kind, rs in (("old", s["old"]), ("synth", s["synth"]),
                             ("pair", s["pair"]), ("new", s["new"])):
                l, fr = source_loss(net, rs, ld, device)
                if l is None:
                    raise SystemExit(f"{run_id} step {step}: {kind} not trainable")
                src_loss[kind], frames[kind] = l, fr
            if frames["pair"] != mf:
                raise SystemExit(f"{run_id} step {step}: pair frames mismatch")
            if frames["synth"] != sum(conv_len(int(feat_of(r, ld).shape[0])) for r in s["synth"]):
                raise SystemExit("synth frames mismatch")
            pair_scaled = src_loss["pair"] if pw == 1.0 else src_loss["pair"] * pw
            total = src_loss["old"] + src_loss["synth"] + pair_scaled + src_loss["new"]
            gv = {"old": grad_vec(src_loss["old"], params),
                  "synth": grad_vec(src_loss["synth"], params),
                  "pair": grad_vec(pair_scaled, params),
                  "new": grad_vec(src_loss["new"], params)}
            gn = {k: norm(v) for k, v in gv.items()}
            pair_cos = {k: cosine(gv["pair"], gv[k]) for k in ("old", "synth", "new")}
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
                                  "pair_weight": round(pw, 8),
                                  "pair_weight_num": wnum, "pair_weight_den": wden,
                                  "frames_k_pair": kf, "frames_mixed_pair": mf,
                                  "pair_loss_unscaled": round(float(src_loss["pair"]), 4),
                                  "pair_loss_scaled": round(float(pair_scaled), 4),
                                  "loss": round(losses[-1], 4),
                                  "grad_norm_by_source": {k: round(v, 2) for k, v in gn.items()},
                                  "pair_grad_cosine": {k: round(v, 4) for k, v in pair_cos.items()},
                                  "clip_before": round(pre, 2), "clip_after": round(post, 2),
                                  "frames_by_source": frames,
                                  "ordered_pair_pcm": [r["pcm"] for r in s["pair"]],
                                  "pair_meta": s["pair_meta"],
                                  "ordered_samples": [{"kind": ("pair" if i in (15, 16) else
                                                               ("old" if i < 9 else ("synth" if i < 15 else "new"))),
                                                       "id": r["id"], "pcm_sha256": r["pcm"],
                                                       "path": r["wav"]} for i, r in enumerate(s["rows"])],
                                  "weight_sha256": weight_sha(net)}, ensure_ascii=False) + "\n")
            log.flush()
            if step in (20, 50, 100, 200, 300, 400) or step == args.steps:
                ck = Path(args.out) / f"{run_id}_s{step}.pt"
                torch.save({"opt": opt.state_dict(), "model": net.state_dict(), "cfg": net.config(),
                            "strides": net.config()["strides"], "vocab": ctcscore.VOCAB,
                            "params": net.config()["params"], "steps": step, "run_id": run_id,
                            "arm": "fold", "speaker": args.speaker, "seed": args.seed,
                            "init": args.init, "init_sha256": sha_file(args.init),
                            "pipeline_hash": pipe["param_hash"],
                            "loader_version": loader5.LOADER_VERSION,
                            "weight_sha256": weight_sha(net)}, ck)
                print(json.dumps({"ckpt": str(ck), "step": step}), flush=True)
    summary = {"run_id": run_id, "speaker": args.speaker, "seed": args.seed,
               "steps": args.steps, "init_sha256": sha_file(args.init),
               "frames_total": frames_tot, "loss_first": round(losses[0], 4),
               "loss_last": round(losses[-1], 4),
               "grad_mean": {k: round(float(np.mean(v)), 2) for k, v in gsrc.items()},
               "weight_sha256_final": weight_sha(net), "wall_s": round(time.time() - t0, 1),
               "log": str(logf)}
    (HERE / f"TRAIN22_{run_id}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                                 encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("run_id", "steps", "frames_total", "loss_last")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
