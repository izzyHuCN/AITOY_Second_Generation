"""035 ZCode-A · F20000 public parent -> same 032 C frozen stream specialization.
Only parent changes vs 034 F5adapt (F20000 instead of F5000); fresh AdamW, seed 1401,
400 steps, checkpoints 50/100/200/400. Order controlled by driver: S04,S01,S02,S03.
"""
import argparse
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
import common35 as C  # noqa: E402

T22 = C.T22
D = C.D


def grad_groups(model):
    sq = {"conv": 0.0, "gru": 0.0, "fc": 0.0}
    for name, p in model.named_parameters():
        if p.grad is None:
            continue
        k = "conv" if name.startswith("conv") else ("gru" if name.startswith("gru") else "fc")
        sq[k] += float(p.grad.pow(2).sum())
    return {k: round(v ** 0.5, 4) for k, v in sq.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--speaker", required=True, choices=("S01", "S02", "S03", "S04"))
    ap.add_argument("--seed", type=int, default=1401)
    ap.add_argument("--steps", type=int, default=400)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--cache-dir", default=str(HERE / "featcache"))
    args = ap.parse_args()
    assert args.threads <= 1, "one single-thread local training process for ZCode-A"
    run_id = args.run_id or f"F20_{args.speaker}_{args.seed}"
    logdir = HERE / "logs"; rundir = HERE / "runs"
    logdir.mkdir(exist_ok=True); rundir.mkdir(exist_ok=True)
    logpath = logdir / f"{run_id}.jsonl"
    if logpath.exists():
        raise SystemExit(f"log exists: {logpath}")
    torch.set_num_threads(args.threads)
    random.seed(args.seed); np.random.seed(args.seed % (2 ** 32)); torch.manual_seed(args.seed)
    t_init0 = time.time()
    ld, pipe, streams, bal_stats, synth_stats = C.build_c_stream(
        args.speaker, args.seed, args.steps, args.cache_dir)
    same32 = C.verify_same_as_032c(streams, ld, args.speaker, args.seed, args.steps)
    held = set()
    for r in C.csvrows(D / "018_录音预审" / ("dev.csv" if args.speaker == "S04" else "train_candidate.csv")):
        if r["speaker"] == args.speaker:
            held.add(r["pcm_sha256"])
    devpcm = {r["sha256"] for r in C.jl(D / "zcode-training-010" / "BATCH_009_V2.jsonl")
              if r.get("role") == "dev"}
    leak = sum(1 for s in streams for r in s["rows"] if T22.ld_pcm(r) in held)
    devleak = sum(1 for s in streams for r in s["rows"] if T22.ld_pcm(r) in devpcm)
    if leak or devleak:
        raise SystemExit(f"leak held={leak} dev98={devleak}")
    net, fck = C.load_f20000()
    net.train()
    device = torch.device("cpu")
    params = list(net.parameters())
    opt = torch.optim.AdamW(params, lr=args.lr)
    assert len(opt.state) == 0, "optimizer must be freshly reset"
    three_way = {"len_checks": 0, "logits_checks": 0, "ctc_length_checks": 0, "mismatches": 0}
    letter_acc = Counter()
    losses = []
    frames_tot = 0
    trainable_tot = 0
    skipped_tot = 0
    frames_src_tot = Counter()
    step_records = {}
    ref_ev = {int(x["step"]): x for x in C.jl(D / "032" / "ZCode-A" / "logs" /
                                              f"C_{args.speaker}_{args.seed}.jsonl")
              if x.get("event") == "step"}
    t0 = time.time()
    with logpath.open("w", encoding="utf-8") as log:
        start = {
            "event": "start", "run_id": run_id, "arm": "F20000_specialized",
            "fold": f"{args.speaker}_{args.seed}", "heldout": args.speaker, "seed": args.seed,
            "steps": args.steps, "lr": args.lr, "threads": args.threads,
            "pipeline_hash": C.PIPE_HASH, "positions": 21,
            "parent": "f20000_public_pretrained",
            "parent_file": str(C.F20000_PATH), "parent_file_sha256": C.F20000_FILE_SHA,
            "parent_state_sha256": C.F20000_STATE_SHA, "parent_step": 20000,
            "parent_manifest_sha256": C.F20000_MANIFEST_SHA,
            "optimizer_reset": True, "optimizer_state_loaded": False,
            "parent_weights": {"file": str(C.F20000_PATH), "sha256": C.F20000_STATE_SHA,
                               "restarted_per_fold": True, "never_from_other_fold": True,
                               "never_from_x1": True, "never_from_p500": True,
                               "never_from_f5adapt": True},
            "model_cfg": net.config(), "length_aware": True,
            "same_stream_032C": same32, "bal_stats": bal_stats, "synth_schedule": synth_stats,
            "heldout_pcm_leak": leak, "dev98_pcm_leak": devleak,
            "setup_wall_s": round(t0 - t_init0, 2),
            "peak_working_set_mb_start": C.C33.peak_working_set_mb(),
        }
        log.write(json.dumps(start, ensure_ascii=False) + "\n")
        for s in streams:
            step = s["step"]
            kf = sum(T22.conv_len(int(T22.feat_of(r, ld).shape[0])) for r in s["krows"])
            mf = sum(T22.conv_len(int(T22.feat_of(r, ld).shape[0])) for r in s["pair"])
            wnum, wden = min(kf, mf), mf
            pw = wnum / wden
            total, frames, lstats, tr_n, sk_n = C.combined_loss35(
                net, (("old", s["old"]), ("synth", s["synth"]), ("pair", s["pair"]), ("new", s["new"])),
                ld, device, pw, three_way, letter_acc)
            if frames != ref_ev[step]["frames_by_source"]:
                raise SystemExit(f"step {step} frames_by_source {frames} != 032C {ref_ev[step]['frames_by_source']}")
            trainable_tot += tr_n; skipped_tot += sk_n
            for k, v in frames.items():
                frames_src_tot[k] += v
            opt.zero_grad(set_to_none=True)
            total.backward()
            gg = grad_groups(net)
            pre = float(torch.nn.utils.clip_grad_norm_(params, 5.0))
            post = float(torch.sqrt(sum((p.grad.pow(2).sum() for p in params if p.grad is not None),
                                        torch.tensor(0.0))))
            opt.step()
            losses.append(float(total.detach()))
            frames_tot += sum(frames.values())
            wsha = C.weight_sha(net)
            ordered, bdig = C.ordered_records(s["rows"])
            rec = {
                "event": "step", "arm": "F20000_specialized", "step": step,
                "pair_weight": round(pw, 8), "pair_weight_num": wnum, "pair_weight_den": wden,
                "frames_k_pair": kf, "frames_mixed_pair": mf,
                "loss": round(float(total.detach()), 4), "clip_before": round(pre, 2),
                "clip_after": round(post, 2), "grad_groups_l2": gg,
                "frames_by_source": frames, "trainable_items": tr_n, "skipped_items": sk_n,
                "ordered_samples": [
                    {"kind": kind, "id": r["id"], "pcm_sha256": T22.ld_pcm(r),
                     "speaker": r.get("speaker", "")}
                    for kind, r in zip([x[0] for x in ordered], s["rows"])],
                "batch_digest": bdig, "weight_sha256": wsha,
                "three_way_asserts": dict(three_way), "letter": lstats,
            }
            log.write(json.dumps(rec, ensure_ascii=False) + "\n")
            log.flush()
            step_records[step] = rec
            if step in (50, 100, 200, 400) or step == args.steps:
                meta = {
                    "steps": step, "run_id": run_id, "arm": "F20000_specialized", "speaker": args.speaker,
                    "seed": args.seed, "parent": "f20000_public_pretrained",
                    "parent_file_sha256": C.F20000_FILE_SHA,
                    "parent_state_sha256": C.F20000_STATE_SHA, "parent_step": 20000,
                    "optimizer_reset": True, "pipeline_hash": C.PIPE_HASH,
                    "parent_weights": {"init_sha256": C.F20000_STATE_SHA, "restarted_per_fold": True},
                    "weight_sha256": wsha, "params": net.config()["params"],
                }
                exp = {"model": net.state_dict(), "cfg": net.config(),
                       "strides": net.config()["strides"], "vocab": T22.ctcscore.VOCAB, **meta}
                torch.save(exp, rundir / f"{run_id}_s{step}.pt")
                print(json.dumps({"ckpt": str(rundir / f"{run_id}_s{step}.pt"), "step": step,
                                  "weight_sha256": wsha}), flush=True)
    at_steps = {}
    for st in (50, 100, 200, 400):
        if st in step_records:
            r = step_records[st]
            at_steps[str(st)] = {
                "loss": r["loss"], "clip_before": r["clip_before"], "clip_after": r["clip_after"],
                "grad_groups_l2": r["grad_groups_l2"], "frames_by_source": r["frames_by_source"],
                "letter": r["letter"], "trainable_items": r["trainable_items"],
                "skipped_items": r["skipped_items"],
            }
    ft = letter_acc["frames"]
    summary = {
        "run_id": run_id, "arm": "F20000_specialized", "speaker": args.speaker, "seed": args.seed,
        "steps": args.steps, "parent": "f20000_public_pretrained",
        "parent_file_sha256": C.F20000_FILE_SHA, "parent_state_sha256": C.F20000_STATE_SHA,
        "parent_step": 20000, "optimizer_reset": True, "pipeline_hash": C.PIPE_HASH,
        "threads": args.threads, "model_cfg": net.config(), "length_aware": True,
        "same_stream_032C": same32, "heldout_pcm_leak": leak, "dev98_pcm_leak": devleak,
        "frames_total": frames_tot, "frames_by_source_total": dict(frames_src_tot),
        "trainable_items_total": trainable_tot, "skipped_items_total": skipped_tot,
        "total_slots": args.steps * 21,
        "loss_first": round(losses[0], 4), "loss_last": round(losses[-1], 4),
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
        "wall_s": round(time.time() - t0, 2), "setup_wall_s": round(t0 - t_init0, 2),
        "peak_working_set_mb": C.C33.peak_working_set_mb(),
        "log": str(logpath), "bal_stats": bal_stats, "synth_schedule": synth_stats,
    }
    (HERE / f"TRAIN35_{run_id}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                                 encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("run_id", "steps", "frames_total", "loss_last",
                                              "wall_s", "weight_sha256_final", "peak_working_set_mb",
                                              "trainable_items_total", "skipped_items_total",
                                              "three_way_asserts")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
