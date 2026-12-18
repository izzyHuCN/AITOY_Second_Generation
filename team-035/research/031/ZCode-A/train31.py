"""031 ZCode-A · main training comparison.

Arms:
  ORIG : 022F original recipe (kept for repro only; main control reuses frozen 022F seed1401 weights)
  BAL  : speaker-balanced real arm. Same 400 steps, same 21 slots, synth6 + pair2 (P/K fold table)
         unchanged; the 13 old9+new4 real slots are redrawn by: shuffled speaker cycle over all
         permitted training real speakers (USER + non-heldout colleague P-pool speakers), then a
         shuffled sentence cycle within that speaker. Keeps real/synth ratio, loss grouping and
         scale identical. Logs per-speaker contribution and repetition.
  P135 : separate ablation (NOT part of main comparison): ORIG recipe with first synth slot (slot 9)
         replaced by cycling uniformly over Q/pilot135.csv training-eligible rows; 6 synth slots kept.
All arms start from 010-X1 (same parent sha), are trained per fold, 1 thread (<=2 total).
"""
import argparse
import copy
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

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(D / "022" / "ZCode-A"))
sys.path.insert(0, str(D.parents[1] / "handoff" / "zcode-ctc"))
import train22 as T22  # noqa: E402

X1 = T22.X1
X1_SHA = T22.X1_SHA


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def weight_sha(model):
    h = hashlib.sha256()
    sd = model.state_dict()
    for k in sorted(sd):
        h.update(k.encode())
        h.update(sd[k].detach().cpu().numpy().tobytes())
    return h.hexdigest()


def jl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8-sig").splitlines() if l.strip()]


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def load_vindex():
    return {r["v_id"]: r for r in jl(D / "harness-desktop-005" / "corpus" / "v_index.jsonl")}


def build_speaker_pools(old, new, heldout, seed):
    """Return dict speaker->list[row]; only permitted real training recordings, heldout excluded."""
    vindex = load_vindex()
    pools = {"USER": []}
    for rid, r in old.items():
        rr = dict(r); rr["speaker"] = "USER"; rr["source_kind"] = "user_old"
        assert rr["text"] == vindex[rid]["text"]
        pools["USER"].append(rr)
    for rid, r in new.items():
        rr = dict(r); rr["speaker"] = "USER"; rr["source_kind"] = "user_new"
        assert rr["text"] == vindex[rid]["text"]
        pools["USER"].append(rr)
    pairs = jl(D / "018" / "ZCode-A" / "pairs_final_018.jsonl")
    dseed = "1401" if int(seed) == 1401 else "1402"
    for r in pairs:
        if r["speaker"] == heldout:
            continue
        if r["speaker"] not in pools:
            pools[r["speaker"]] = []
        wav = D / "018" / "ZCode-A" / "data" / f"real_wav2_{dseed}" / f"{r['V']}_{r['speaker']}.wav"
        if not wav.exists():
            raise SystemExit(f"missing colleague audio {wav}")
        assert r["text"] == vindex[r["V"]]["text"], (r["V"], r["text"])
        pools[r["speaker"]].append({
            "id": f"{r['V']}__{r['speaker']}__real", "text": r["text"], "wav": str(wav),
            "file_sha256": r["real_file_sha256"], "hash_kind": "file",
            "pcm": r["real_pcm_sha256"], "speaker": r["speaker"], "source_kind": "colleague_real",
            "V": r["V"],
        })
    # verify file/pcm hashes of colleague pool once
    for sp, rows in pools.items():
        for r in rows:
            if r["source_kind"] == "colleague_real":
                raw = Path(r["wav"]).read_bytes()
                if hashlib.sha256(raw).hexdigest() != r["file_sha256"]:
                    raise SystemExit(f"colleague file hash mismatch {r['id']}")
                import wave, io
                with wave.open(io.BytesIO(raw)) as w:
                    pcm = w.readframes(w.getnframes())
                if hashlib.sha256(pcm).hexdigest() != r["pcm"]:
                    raise SystemExit(f"colleague pcm hash mismatch {r['id']}")
    return pools


def make_p135_rows():
    rows = []
    for r in csvrows(D / "030_总控验收" / "pilot135.csv"):
        if r.get("training_eligible") != "1" or r.get("qc_status") != "pass":
            continue
        p = D / r["audio_path"]
        if not p.exists():
            raise SystemExit(f"missing pilot135 audio {p}")
        if sha_file(p) != r["sha256"]:
            raise SystemExit(f"pilot135 file hash mismatch {r['target_id']}")
        rows.append({"id": f"{r['target_id']}__p135__{r['voice_id']}__{r['mode']}",
                     "text": r["transcript"], "wav": str(p), "hash_kind": "pcm",
                     "pcm": r["pcm_sha256"], "speaker": r["voice_id"],
                     "source_kind": "pilot135", "V": r["target_id"]})
    if len(rows) != 135:
        raise SystemExit(f"pilot135 rows {len(rows)} != 135")
    return rows


def apply_balanced(streams, pools, seed, steps):
    rng = random.Random(seed * 1000003 + 31337)
    speakers = sorted(pools)
    slots_per_step = 13
    total = steps * slots_per_step
    sched = []
    while len(sched) < total:
        cyc = list(speakers)
        rng.shuffle(cyc)
        sched.extend(cyc)
    sched = sched[:total]
    queues = {sp: [] for sp in speakers}

    def draw(sp):
        if not queues[sp]:
            q = list(pools[sp])
            rng.shuffle(q)
            queues[sp] = q
        return queues[sp].pop()

    out = copy.deepcopy(streams)
    idx = 0
    per_step_meta = []
    counts = Counter()
    seen = defaultdict(set)
    sentence_seen = defaultdict(set)
    for s in out:
        metas = []
        for slot in list(range(0, 9)) + list(range(17, 21)):
            sp = sched[idx]; idx += 1
            row = draw(sp)
            assert row["speaker"] == sp
            s["rows"][slot] = row
            counts[sp] += 1
            seen[sp].add(row["id"])
            sentence_seen[sp].add(row.get("V") or row["id"])
            metas.append({"slot": slot, "group": "old" if slot < 9 else "new", "speaker": sp,
                          "id": row["id"], "source_kind": row["source_kind"],
                          "V": row.get("V", row["id"].split("__")[0]), "text": row["text"]})
        s["old"] = s["rows"][:9]
        s["new"] = s["rows"][17:21]
        s["bal_meta"] = metas
        per_step_meta.append(metas)
    stats = {
        "speakers": speakers, "steps": steps, "slots_per_step": slots_per_step,
        "draws_total": sum(counts.values()),
        "per_speaker_draws": dict(sorted(counts.items())),
        "per_speaker_unique_recordings": {sp: len(seen[sp]) for sp in speakers},
        "per_speaker_repeat_rate_draws_per_unique": {
            sp: round(counts[sp] / len(seen[sp]), 4) if seen[sp] else None for sp in speakers},
        "per_speaker_unique_texts_V": {sp: len(sentence_seen[sp]) for sp in speakers},
        "speaker_schedule_balanced": max(counts.values()) - min(counts.values()) <= 1,
        "min_per_speaker_draws": min(counts.values()), "max_per_speaker_draws": max(counts.values()),
        "rng_seed": seed * 1000003 + 31337,
        "first_step_meta": per_step_meta[0] if per_step_meta else None,
    }
    return out, stats, per_step_meta


def apply_p135(streams, seed, steps):
    rows = make_p135_rows()
    rng = random.Random(seed * 1000003 + 135)
    order = list(rows); rng.shuffle(order)
    q = list(order)
    out = copy.deepcopy(streams)
    meta = []
    for s in out:
        if not q:
            q = list(rows); rng.shuffle(q)
        row = q.pop()
        s["rows"][9] = row
        s["synth"][0] = row
        s["p135_meta"] = {"slot": 9, "id": row["id"], "V": row["V"], "voice": row["speaker"]}
        meta.append(s["p135_meta"])
    return out, {"p135_rows": len(rows), "draws": len(meta), "unique_used": len({m["id"] for m in meta}),
                 "first": meta[0] if meta else None}, meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--speaker", required=True, choices=("S01", "S02", "S03", "S04"))
    ap.add_argument("--seed", type=int, default=1401)
    ap.add_argument("--arm", required=True, choices=("ORIG", "BAL", "P135"))
    ap.add_argument("--steps", type=int, default=400)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--out", default=str(HERE / "runs"))
    ap.add_argument("--logdir", default=str(HERE / "logs"))
    ap.add_argument("--cache-dir", default=str(HERE / "featcache"))
    args = ap.parse_args()
    assert args.threads <= 2, "CPU limit is 2 threads"
    run_id = args.run_id or f"{args.arm}_{args.speaker}_{args.seed}"
    outdir = Path(args.out); logdir = Path(args.logdir)
    outdir.mkdir(parents=True, exist_ok=True); logdir.mkdir(parents=True, exist_ok=True)
    logpath = logdir / f"{run_id}.jsonl"
    if logpath.exists():
        raise SystemExit(f"log exists: {logpath}")
    if args.arm == "P135" and args.seed != 1401:
        pass
    torch.set_num_threads(args.threads)
    random.seed(args.seed); np.random.seed(args.seed % (2 ** 32)); torch.manual_seed(args.seed)
    if sha_file(X1) != X1_SHA:
        raise SystemExit("X1 sha mismatch")
    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    assert pipe["param_hash"] == "06ba6c1b4ce7c054"
    ld = T22.loader5.CleanLoader(pipe, cache_dir=args.cache_dir)
    ld.memos = {}
    old, new = ld.target_old(), ld.new200()
    local = T22.local_pool()
    base = T22.build_fold(args.speaker, args.seed, args.steps, old, new, local)
    vindex = load_vindex()
    pools = None
    bal_stats = None
    bal_meta = None
    p135_meta = None
    p135_stats = None
    if args.arm == "ORIG":
        streams = base
    elif args.arm == "BAL":
        pools = build_speaker_pools(old, new, args.speaker, args.seed)
        streams, bal_stats, bal_meta = apply_balanced(base, pools, args.seed, args.steps)
    else:
        streams, p135_stats, p135_meta = apply_p135(base, args.seed, args.steps)
    # heldout isolation check
    held = set()
    for r in csvrows(D / "018_录音预审" / ("dev.csv" if args.speaker == "S04" else "train_candidate.csv")):
        if r["speaker"] == args.speaker:
            held.add(r["pcm_sha256"])
    leak = sum(1 for s in streams for r in s["rows"] if T22.ld_pcm(r) in held)
    if leak:
        raise SystemExit(f"heldout PCM leak {leak}")
    if args.arm == "BAL":
        for sp, rows in pools.items():
            assert sp != args.speaker
            for r in rows:
                if r["pcm"] in held:
                    raise SystemExit(f"balanced pool leak {sp} {r['id']}")
    device = torch.device("cpu")
    net = T22.M.build("x1_109k")
    xck = torch.load(str(X1), map_location="cpu", weights_only=True)
    net.load_state_dict(xck["model"], strict=True)
    net.train()
    params = list(net.parameters())
    opt = torch.optim.AdamW(params, lr=args.lr)
    losses, frames_tot = [], 0
    t0 = time.time()
    with logpath.open("w", encoding="utf-8") as log:
        log.write(json.dumps({"event": "start", "run_id": run_id, "arm": args.arm,
                              "fold": f"{args.speaker}_{args.seed}", "heldout": args.speaker,
                              "seed": args.seed, "init": str(X1), "init_sha256": X1_SHA,
                              "parent_weights": {"init": str(X1), "sha256": X1_SHA,
                                                 "restarted_per_fold": True,
                                                 "never_from_other_fold": True},
                              "steps": args.steps, "lr": args.lr, "threads": args.threads,
                              "pipeline_hash": pipe["param_hash"], "positions": 21,
                              "heldout_pcm_leak": leak,
                              "sampling_kind": args.arm,
                              "bal_stats": bal_stats, "p135_stats": p135_stats},
                         ensure_ascii=False) + "\n")
        for s in streams:
            step = s["step"]
            kf = sum(T22.conv_len(int(T22.feat_of(r, ld).shape[0])) for r in s["krows"])
            mf = sum(T22.conv_len(int(T22.feat_of(r, ld).shape[0])) for r in s["pair"])
            wnum, wden = min(kf, mf), mf
            pw = wnum / wden
            src_loss, frames = {}, {}
            for kind, rs in (("old", s["old"]), ("synth", s["synth"]),
                             ("pair", s["pair"]), ("new", s["new"])):
                l, fr = T22.source_loss(net, rs, ld, device)
                if l is None:
                    raise SystemExit(f"{run_id} step {step}: {kind} untrainable")
                src_loss[kind], frames[kind] = l, fr
            if frames["pair"] != mf:
                raise SystemExit("pair frames mismatch")
            pair_scaled = src_loss["pair"] if pw == 1.0 else src_loss["pair"] * pw
            total = src_loss["old"] + src_loss["synth"] + pair_scaled + src_loss["new"]
            opt.zero_grad(set_to_none=True)
            total.backward()
            pre = float(torch.nn.utils.clip_grad_norm_(params, 5.0))
            post = float(torch.sqrt(sum((p.grad.pow(2).sum() for p in params if p.grad is not None),
                                        torch.tensor(0.0))))
            opt.step()
            losses.append(float(total.detach()))
            frames_tot += sum(frames.values())
            wsha = weight_sha(net)
            ordered = []
            for i, r in enumerate(s["rows"]):
                kind = "pair" if i in (15, 16) else ("old" if i < 9 else ("synth" if i < 15 else "new"))
                rec = {"kind": kind, "id": r["id"], "pcm_sha256": T22.ld_pcm(r), "path": r["wav"],
                       "text": r["text"], "intent": vindex[r["id"].split("__")[0]]["intent"],
                       "speaker": r.get("speaker", "")}
                if kind in ("old", "new") and args.arm == "BAL":
                    rec["sampling_meta"] = bal_meta[step - 1][[x["slot"] for x in bal_meta[step - 1]].index(i)]
                if kind == "synth" and args.arm == "P135" and i == 9:
                    rec["p135_meta"] = p135_meta[step - 1]
                ordered.append(rec)
            bdig = hashlib.sha256(json.dumps(
                [[x["kind"], x["id"], x["pcm_sha256"], x.get("speaker", "")] for x in ordered],
                separators=(",", ":")).encode()).hexdigest()
            rec = {"event": "step", "arm": args.arm, "step": step,
                   "pair_weight": round(pw, 8), "pair_weight_num": wnum, "pair_weight_den": wden,
                   "frames_k_pair": kf, "frames_mixed_pair": mf,
                   "loss": round(float(total.detach()), 4), "clip_before": round(pre, 2),
                   "clip_after": round(post, 2), "frames_by_source": frames,
                   "ordered_samples": ordered, "batch_digest": bdig, "weight_sha256": wsha}
            if args.arm == "BAL":
                rec["speakers_old_new"] = dict(Counter(m["speaker"] for m in bal_meta[step - 1]))
            log.write(json.dumps(rec, ensure_ascii=False) + "\n")
            log.flush()
            if step in (20, 200, 400) or step == args.steps:
                meta = {"steps": step, "run_id": run_id, "arm": args.arm, "speaker": args.speaker,
                        "seed": args.seed, "init": str(X1), "init_sha256": X1_SHA,
                        "pipeline_hash": pipe["param_hash"],
                        "parent_weights": {"init_sha256": X1_SHA, "restarted_per_fold": True},
                        "weight_sha256": wsha, "params": net.config()["params"]}
                exp = {"model": net.state_dict(), "cfg": net.config(), "strides": net.config()["strides"],
                       "vocab": T22.ctcscore.VOCAB, **meta}
                torch.save(exp, outdir / f"{run_id}_s{step}.pt")
                print(json.dumps({"ckpt": str(outdir / f"{run_id}_s{step}.pt"), "step": step,
                                  "weight_sha256": wsha}), flush=True)
    summary = {"run_id": run_id, "arm": args.arm, "speaker": args.speaker, "seed": args.seed,
               "steps": args.steps, "init_sha256": X1_SHA, "pipeline_hash": pipe["param_hash"],
               "threads": args.threads, "frames_total": frames_tot,
               "loss_first": round(losses[0], 4), "loss_last": round(losses[-1], 4),
               "weight_sha256_final": weight_sha(net), "wall_s": round(time.time() - t0, 2),
               "log": str(logpath), "heldout_pcm_leak": leak,
               "sampling": bal_stats if args.arm == "BAL" else (p135_stats if args.arm == "P135" else None)}
    (HERE / f"TRAIN31_{run_id}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                                 encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("run_id", "steps", "frames_total", "loss_last",
                                              "wall_s", "weight_sha256_final") if k in summary},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
