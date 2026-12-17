"""033 ZCode-A · wide acoustic challenge model (H64->H96 BiGRU) trained on the
exact 032 C stream for one leave-one-speaker-out fold (S02 or S04, seed 1401).

Starts from strict gate-level embedding of 010-X1 (old core exact, new connections
small random; fc new columns zero at init => initial logp identical to X1), never
from p500.pt or any other fold. Saves 100/200/400 checkpoints; main step locked 400.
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

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common33 as C  # noqa: E402

T22 = C.T22
T31 = C.T31
T32 = C.T32
D = C.D


def jl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8-sig").splitlines() if l.strip()]


def csvrows(p):
    import csv
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def ordered_records(rows):
    ordered = []
    for i, r in enumerate(rows):
        kind = "pair" if i in (15, 16) else ("old" if i < 9 else ("synth" if i < 15 else "new"))
        ordered.append([kind, r["id"], T22.ld_pcm(r), r.get("speaker", "")])
    digest = hashlib.sha256(json.dumps(ordered, separators=(",", ":")).encode()).hexdigest()
    return ordered, digest


def build_c_stream(speaker, seed, steps, cache_dir):
    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    assert pipe["param_hash"] == C.PIPE_HASH
    ld = T22.loader5.CleanLoader(pipe, cache_dir=str(cache_dir))
    ld.memos = {}
    old, new = ld.target_old(), ld.new200()
    local = T22.local_pool()
    base = T22.build_fold(speaker, seed, steps, old, new, local)
    pools = T31.build_speaker_pools(old, new, speaker, seed)
    bal_streams, bal_stats, _ = T31.apply_balanced(base, pools, seed, steps)
    schedule, synth_stats = T32.build_synth_schedule(steps, seed)
    c_streams, _ = T32.apply_no_tail(bal_streams, schedule)
    return ld, pipe, c_streams, bal_stats, synth_stats


def verify_same_as_032c(streams, ld, speaker, seed, steps):
    """Assert every step digest, pair weight components/frames_by_source equal 032 C log."""
    p = D / "032" / "ZCode-A" / "logs" / f"C_{speaker}_{seed}.jsonl"
    ev = jl(p)
    st = [x for x in ev if x.get("event") == "step"]
    if len(st) != steps:
        raise SystemExit(f"032 C log steps {len(st)} != {steps}")
    mismatch = 0
    for s, ref in zip(streams, st):
        if int(ref["step"]) != int(s["step"]):
            raise SystemExit("step order mismatch")
        _, dig = ordered_records(s["rows"])
        if dig != ref["batch_digest"]:
            mismatch += 1
        kf = sum(T22.conv_len(int(T22.feat_of(r, ld).shape[0])) for r in s["krows"])
        mf = sum(T22.conv_len(int(T22.feat_of(r, ld).shape[0])) for r in s["pair"])
        wnum, wden = min(kf, mf), mf
        if wnum != int(ref["pair_weight_num"]) or wden != int(ref["pair_weight_den"]):
            mismatch += 1
    if mismatch:
        raise SystemExit(f"032 C stream mismatch count={mismatch}")
    # combined digest over all steps
    h = hashlib.sha256()
    for s in streams:
        _, dig = ordered_records(s["rows"])
        h.update(dig.encode())
    return {"same_as_032C": True, "steps_checked": steps, "mismatch": 0,
            "source_log": str(p), "source_log_sha256": C.sha_file(p),
            "stream_digest": h.hexdigest()}


def combined_loss33(net, groups, ld, device, pw, three_way, letter_acc):
    items = []
    for kind, rs in groups:
        w = pw if kind == "pair" else 1.0
        cnt = 0
        for r in rs:
            f = T22.feat_of(r, ld)
            lab = T22.ctcscore.encode(r["text"])
            if not lab:
                continue
            T = int(f.shape[0])
            L = net.conv_len(T)
            three_way["len_checks"] += 1
            if L != T22.conv_len(T) or L != (T + 1) // 2:
                three_way["mismatches"] += 1
                raise SystemExit(f"conv_len mismatch T={T} model={L} ref={T22.conv_len(T)}")
            if L < len(lab) + T22.ctcscore.label_repeats(lab):
                continue
            items.append((kind, f, lab, T, w))
            cnt += 1
        if cnt == 0:
            raise SystemExit(f"{kind} not trainable")
    Tmax = max(it[3] for it in items)
    x = torch.zeros(len(items), 40, Tmax)
    for j, it in enumerate(items):
        x[j, :, :it[3]] = it[1].transpose(0, 1)
    lens = [it[3] for it in items]
    logits = net(x.to(device), lengths=lens)
    Lmax_expected = net.conv_len(Tmax)
    three_way["logits_checks"] += 1
    if int(logits.shape[1]) != Lmax_expected or int(logits.shape[2]) != 29:
        three_way["mismatches"] += 1
        raise SystemExit(f"logits shape {tuple(logits.shape)} != expected T={Lmax_expected} V=29")
    total = 0.0
    frames = Counter()
    letter_totals = Counter()
    for j, (kind, f, lab, T, w) in enumerate(items):
        L = net.conv_len(T)
        three_way["ctc_length_checks"] += 1
        if L != T22.conv_len(T) or int(logits.shape[1]) < L:
            three_way["mismatches"] += 1
            raise SystemExit(f"CTC logits length mismatch item T={T} L={L} logitsT={logits.shape[1]}")
        lp = logits[j, :L].log_softmax(-1).unsqueeze(1)
        l = torch.nn.functional.ctc_loss(
            lp, torch.tensor([lab], device=device), torch.tensor([L], device=device),
            torch.tensor([len(lab)], device=device), blank=0, reduction="sum", zero_infinity=False)
        total = total + l * w
        frames[kind] += L
        seq = logits[j, :L].detach().argmax(-1)
        nb = int((seq != 0).sum())
        sp = int((seq == 1).sum())
        lt = int((seq >= 2).sum())
        letter_totals["frames"] += L
        letter_totals["nonblank"] += nb
        letter_totals["space"] += sp
        letter_totals["letters"] += lt
        letter_totals["utts"] += 1
        if lt > 0:
            letter_totals["utts_with_letter"] += 1
        if nb > 0:
            letter_totals["utts_with_nonblank"] += 1
    ft = letter_totals["frames"]
    stats = {
        "train_items": len(items), "train_frames": ft,
        "train_letter_frame_rate": round(letter_totals["letters"] / ft, 6),
        "train_nonblank_frame_rate": round(letter_totals["nonblank"] / ft, 6),
        "train_blank_frame_rate": round(1 - letter_totals["nonblank"] / ft, 6),
        "train_space_frame_rate": round(letter_totals["space"] / ft, 6),
        "train_utt_with_letter_rate": round(letter_totals["utts_with_letter"] / letter_totals["utts"], 6),
    }
    for k in ("frames", "nonblank", "space", "letters", "utts", "utts_with_letter", "utts_with_nonblank"):
        letter_acc[k] += letter_totals[k]
    return total, dict(frames), stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--speaker", required=True, choices=("S02", "S04"))
    ap.add_argument("--seed", type=int, default=1401)
    ap.add_argument("--steps", type=int, default=400)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--cache-dir", default=str(HERE / "featcache"))
    args = ap.parse_args()
    assert args.threads <= 1, "one single-thread local training process for ZCode-A"
    run_id = args.run_id or f"W_{args.speaker}_{args.seed}"
    logdir = HERE / "logs"
    rundir = HERE / "runs"
    logdir.mkdir(exist_ok=True)
    rundir.mkdir(exist_ok=True)
    logpath = logdir / f"{run_id}.jsonl"
    if logpath.exists():
        raise SystemExit(f"log exists: {logpath}")
    torch.set_num_threads(args.threads)
    random.seed(args.seed)
    np.random.seed(args.seed % (2 ** 32))
    torch.manual_seed(args.seed)
    t_init0 = time.time()
    ld, pipe, streams, bal_stats, synth_stats = build_c_stream(
        args.speaker, args.seed, args.steps, args.cache_dir)
    same32 = verify_same_as_032c(streams, ld, args.speaker, args.seed, args.steps)
    # heldout / dev98 isolation
    held = set()
    for r in csvrows(D / "018_录音预审" / ("dev.csv" if args.speaker == "S04" else "train_candidate.csv")):
        if r["speaker"] == args.speaker:
            held.add(r["pcm_sha256"])
    devpcm = {r["sha256"] for r in jl(D / "zcode-training-010" / "BATCH_009_V2.jsonl")
              if r.get("role") == "dev"}
    leak = sum(1 for s in streams for r in s["rows"] if T22.ld_pcm(r) in held)
    devleak = sum(1 for s in streams for r in s["rows"] if T22.ld_pcm(r) in devpcm)
    if leak or devleak:
        raise SystemExit(f"leak held={leak} dev98={devleak}")
    # parent: strict gate-level embedding of X1 into wide (same initial wide net both folds)
    net, embed_meta = C.embed_x1_into_wide(seed=1401)
    net.train()
    device = torch.device("cpu")
    params = list(net.parameters())
    opt = torch.optim.AdamW(params, lr=args.lr)
    three_way = {"len_checks": 0, "logits_checks": 0, "ctc_length_checks": 0, "mismatches": 0}
    letter_acc = Counter()
    losses = []
    frames_tot = 0
    step_records = {}
    # load 032 C log for frames_by_source cross-check
    ref_ev = {int(x["step"]): x for x in jl(D / "032" / "ZCode-A" / "logs" /
                                              f"C_{args.speaker}_{args.seed}.jsonl")
              if x.get("event") == "step"}
    t0 = time.time()
    with logpath.open("w", encoding="utf-8") as log:
        start = {
            "event": "start", "run_id": run_id, "arm": "wide33_h96", "fold": f"{args.speaker}_{args.seed}",
            "heldout": args.speaker, "seed": args.seed, "steps": args.steps, "lr": args.lr,
            "threads": args.threads, "pipeline_hash": C.PIPE_HASH, "positions": 21,
            "init": str(C.X1), "init_sha256": C.X1_SHA,
            "init_source": "strict gate-level embedding of 010-X1 into H=96 wide; never p500",
            "embed_meta": embed_meta, "model_cfg": net.config(),
            "parent_weights": {"init": str(C.X1), "sha256": C.X1_SHA,
                               "wide_init_weight_sha256": embed_meta["wide_init_weight_sha256"],
                               "restarted_per_fold": True, "never_from_other_fold": True,
                               "never_from_p500": True},
            "same_stream_032C": same32, "bal_stats": bal_stats, "synth_schedule": synth_stats,
            "heldout_pcm_leak": leak, "dev98_pcm_leak": devleak,
            "setup_wall_s": round(t0 - t_init0, 2),
            "peak_working_set_mb_start": C.peak_working_set_mb(),
        }
        log.write(json.dumps(start, ensure_ascii=False) + "\n")
        for s in streams:
            step = s["step"]
            kf = sum(T22.conv_len(int(T22.feat_of(r, ld).shape[0])) for r in s["krows"])
            mf = sum(T22.conv_len(int(T22.feat_of(r, ld).shape[0])) for r in s["pair"])
            wnum, wden = min(kf, mf), mf
            pw = wnum / wden
            total, frames, lstats = combined_loss33(
                net, (("old", s["old"]), ("synth", s["synth"]), ("pair", s["pair"]), ("new", s["new"])),
                ld, device, pw, three_way, letter_acc)
            if frames != ref_ev[step]["frames_by_source"]:
                raise SystemExit(f"step {step} frames_by_source {frames} != 032C "
                                 f"{ref_ev[step]['frames_by_source']}")
            opt.zero_grad(set_to_none=True)
            total.backward()
            gn = C.grad_norm_groups(net)
            pre = float(torch.nn.utils.clip_grad_norm_(params, 5.0))
            post = float(torch.sqrt(sum((p.grad.pow(2).sum() for p in params if p.grad is not None),
                                        torch.tensor(0.0))))
            opt.step()
            losses.append(float(total.detach()))
            frames_tot += sum(frames.values())
            wsha = C.weight_sha(net)
            ordered, bdig = ordered_records(s["rows"])
            rec = {
                "event": "step", "arm": "wide33_h96", "step": step,
                "pair_weight": round(pw, 8), "pair_weight_num": wnum, "pair_weight_den": wden,
                "frames_k_pair": kf, "frames_mixed_pair": mf,
                "loss": round(float(total.detach()), 4), "clip_before": round(pre, 2),
                "clip_after": round(post, 2), "grad_norm_old_core_l2": round(gn["old_core_l2"], 4),
                "grad_norm_new_connect_l2": round(gn["new_connect_l2"], 4),
                "frames_by_source": frames,
                "ordered_samples": [
                    {"kind": kind, "id": r["id"], "pcm_sha256": T22.ld_pcm(r),
                     "speaker": r.get("speaker", "")}
                    for kind, r in zip([x[0] for x in ordered], s["rows"])],
                "batch_digest": bdig, "weight_sha256": wsha,
                "three_way_asserts": dict(three_way),
                "letter": lstats,
            }
            log.write(json.dumps(rec, ensure_ascii=False) + "\n")
            log.flush()
            step_records[step] = rec
            if step in (100, 200, 400) or step == args.steps:
                meta = {
                    "steps": step, "run_id": run_id, "arm": "wide33_h96", "speaker": args.speaker,
                    "seed": args.seed, "init": str(C.X1), "init_sha256": C.X1_SHA,
                    "wide_init_weight_sha256": embed_meta["wide_init_weight_sha256"],
                    "pipeline_hash": C.PIPE_HASH, "arch": C.WIDE_ARCH,
                    "parent_weights": {"init_sha256": C.X1_SHA, "restarted_per_fold": True},
                    "weight_sha256": wsha, "params": net.config()["params"],
                    "param_groups": embed_meta["param_groups"],
                }
                exp = {"model": net.state_dict(), "cfg": net.config(),
                       "strides": net.config()["strides"], "vocab": T22.ctcscore.VOCAB, **meta}
                torch.save(exp, rundir / f"{run_id}_s{step}.pt")
                print(json.dumps({"ckpt": str(rundir / f"{run_id}_s{step}.pt"), "step": step,
                                  "weight_sha256": wsha}), flush=True)
    # summary
    at_steps = {}
    for st in (100, 200, 400):
        if st in step_records:
            r = step_records[st]
            at_steps[str(st)] = {
                "loss": r["loss"], "clip_before": r["clip_before"], "clip_after": r["clip_after"],
                "grad_norm_old_core_l2": r["grad_norm_old_core_l2"],
                "grad_norm_new_connect_l2": r["grad_norm_new_connect_l2"],
                "frames_by_source": r["frames_by_source"], "letter": r["letter"],
            }
    ft = letter_acc["frames"]
    summary = {
        "run_id": run_id, "arm": "wide33_h96", "speaker": args.speaker, "seed": args.seed,
        "steps": args.steps, "init_sha256": C.X1_SHA,
        "wide_init_weight_sha256": embed_meta["wide_init_weight_sha256"],
        "pipeline_hash": C.PIPE_HASH, "threads": args.threads, "model_cfg": net.config(),
        "embed_meta": embed_meta, "same_stream_032C": same32,
        "heldout_pcm_leak": leak, "dev98_pcm_leak": devleak,
        "frames_total": frames_tot, "loss_first": round(losses[0], 4),
        "loss_last": round(losses[-1], 4),
        "at_steps": at_steps,
        "letter_training_batch_all_steps": {
            "frames": ft, "nonblank_frames": letter_acc["nonblank"],
            "letter_frames": letter_acc["letters"], "space_frames": letter_acc["space"],
            "nonblank_frame_rate": round(letter_acc["nonblank"] / ft, 6),
            "letter_frame_rate": round(letter_acc["letters"] / ft, 6),
            "space_frame_rate": round(letter_acc["space"] / ft, 6),
            "utts": letter_acc["utts"], "utts_with_letter": letter_acc["utts_with_letter"],
            "utt_with_letter_rate": round(letter_acc["utts_with_letter"] / letter_acc["utts"], 6),
        },
        "three_way_asserts": dict(three_way),
        "weight_sha256_final": step_records[args.steps]["weight_sha256"],
        "wall_s": round(time.time() - t0, 2),
        "setup_wall_s": round(t0 - t_init0, 2),
        "peak_working_set_mb": C.peak_working_set_mb(),
        "log": str(logpath),
        "bal_stats": bal_stats, "synth_schedule": synth_stats,
    }
    (HERE / f"TRAIN33_{run_id}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                                 encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("run_id", "steps", "frames_total", "loss_last",
                                              "wall_s", "weight_sha256_final", "peak_working_set_mb",
                                              "three_way_asserts")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
