"""032 ZCode-A · C (new-voice full-1000 synth6) and D (C + colleague cap 8 in 13 real slots).

A = frozen 022F, B = frozen 031 BAL. C keeps B's real old9+new4 draws, pair2 (P/K fold
table) and loss exactly; replaces synth6 slots with Q/no_tail.csv (2945 rows, 24 new
voices): first 2000 slots cover all 1000 target sentences twice (different voices
preferred), remaining 400 slots fixed-seed sampled from unused rows.
D = C with each colleague recording capped at 8 uses in the 13 old+new real slots;
overflow goes to least-used USER recordings (PCM-identified); pair2 unchanged; actual
peak including pair2 is recorded.
All arms start from same 010-X1 parent; 400 steps; 100/200/400 checkpoints.
"""
import argparse
import copy
import csv
import hashlib
import heapq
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
sys.path.insert(0, str(D / "031" / "ZCode-A"))
sys.path.insert(0, str(D.parents[1] / "handoff" / "zcode-ctc"))
import train22 as T22  # noqa: E402
import train31 as T31  # noqa: E402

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


def no_tail_rows():
    vindex = load_vindex()
    out = []
    for r in csvrows(D / "031_总控验收" / "no_tail.csv"):
        if r["transcript"] != vindex[r["target_id"]]["text"]:
            raise SystemExit(f"no_tail text mismatch {r['target_id']}")
        out.append({
            "id": f"{r['target_id']}__newv__{r['voice_id']}", "text": r["transcript"],
            "wav": str(D / r["audio_path"]), "hash_kind": "pcm", "pcm": r["pcm_sha256"],
            "file_sha256": r["sha256"], "speaker": r["voice_id"], "V": r["target_id"],
            "qc_status": r["qc_status"], "qc_notes": r.get("qc_notes", ""),
            "voice_id": r["voice_id"], "mode": r["mode"], "source_kind": "no_tail_newvoice",
        })
    return out


def build_synth_schedule(steps=400, seed=1401, slots_per_step=6):
    rows = no_tail_rows()
    byv = defaultdict(list)
    for r in rows:
        byv[r["V"]].append(r)
    for v in byv:
        byv[v].sort(key=lambda r: r["voice_id"])
    targets = sorted(byv)
    pass1, pass2 = [], []
    diff_voice = 0
    single_voice = []
    for v in targets:
        rs = byv[v]
        r1 = rs[0]
        r2 = rs[1] if len(rs) > 1 else rs[0]
        if r2 is r1:
            single_voice.append(v)
        else:
            diff_voice += 1
        pass1.append(r1)
        pass2.append(r2)
    used_sha = {r["sha256"] for r in rows if any(r is x for x in pass1 + pass2)} if False else set()
    # faster used set by object identity mapping via (id)
    used_ids = {x["id"] for x in pass1 + pass2}
    remaining = [r for r in rows if r["id"] not in used_ids]
    rng = random.Random(seed)
    extra = rng.sample(remaining, steps * slots_per_step - 2 * len(targets))
    schedule = pass1 + pass2 + extra
    if len(schedule) != steps * slots_per_step:
        raise SystemExit("synth schedule length mismatch")
    # checks: every target exactly twice in first 2000
    first = Counter(r["V"] for r in pass1 + pass2)
    if len(first) != 1000 or any(x != 2 for x in first.values()):
        raise SystemExit("first two passes coverage mismatch")
    stats = {
        "rows_pool": len(rows), "targets": len(targets), "voices": len({r["speaker"] for r in rows}),
        "first_two_passes_slots": len(pass1) + len(pass2),
        "pass1_targets": len(pass1), "pass2_targets": len(pass2),
        "different_voice_targets": diff_voice, "single_voice_targets": len(single_voice),
        "single_voice_ids": single_voice,
        "remaining_sampled": len(extra), "remaining_pool": len(remaining),
        "seed": seed, "unique_rows_used": len({r["id"] for r in schedule}),
        "slot_qc": dict(Counter(r["qc_status"] for r in schedule)),
        "pass_targets_in_schedule": len({r["V"] for r in schedule if r["qc_status"] == "pass"}),
        "review_targets_in_schedule": len({r["V"] for r in schedule if r["qc_status"] == "review"}),
        "first_2000_qc": dict(Counter(r["qc_status"] for r in pass1 + pass2)),
        "extra400_qc": dict(Counter(r["qc_status"] for r in extra)),
        "first_2000_unique_rows": len({r["id"] for r in pass1 + pass2}),
    }
    return schedule, stats


def apply_no_tail(streams, schedule, slots_per_step=6):
    out = copy.deepcopy(streams)
    meta = []
    for s in out:
        step = s["step"]
        chunk = schedule[(step - 1) * slots_per_step: step * slots_per_step]
        if len(chunk) != slots_per_step:
            raise SystemExit("synth chunk size")
        s["synth"] = list(chunk)
        for j, r in enumerate(chunk):
            s["rows"][9 + j] = r
        s["no_tail_meta"] = [{"slot": 9 + j, "id": r["id"], "V": r["V"], "voice_id": r["voice_id"],
                              "mode": r["mode"], "qc_status": r["qc_status"],
                              "qc_notes": r["qc_notes"]} for j, r in enumerate(chunk)]
        meta.append(s["no_tail_meta"])
    return out, meta


def apply_colleague_cap8(streams, pools, cap=8):
    """Process BAL old/new draws in original step/slot order; cap colleague recordings at 8,
    overflow to least-used USER recordings (PCM identity)."""
    out = copy.deepcopy(streams)
    # USER rows unique by pcm (1102)
    user_by_pcm = {}
    for r in pools["USER"]:
        user_by_pcm[r["pcm"]] = r
    if len(user_by_pcm) != 1102:
        raise SystemExit(f"USER unique PCM {len(user_by_pcm)}")
    user_rows = [user_by_pcm[k] for k in sorted(user_by_pcm)]
    user_idx = {r["pcm"]: i for i, r in enumerate(user_rows)}
    user_use = Counter()
    heap = [(0, i, r) for i, r in enumerate(user_rows)]
    heapq.heapify(heap)
    col_use = Counter()
    overflow_total = 0
    meta_all = []
    for s in out:
        metas = []
        for slot in list(range(0, 9)) + list(range(17, 21)):
            row = s["rows"][slot]
            speaker = row.get("speaker", "")
            if speaker == "USER":
                pcm = T22.ld_pcm(row)
                user_use[pcm] += 1
                # keep heap consistent for this user recording (lazy push)
                heapq.heappush(heap, (user_use[pcm], user_idx[pcm], user_rows[user_idx[pcm]]))
                newrow = row
                overflow = 0
            else:
                pcm = T22.ld_pcm(row)
                if col_use[pcm] < cap:
                    col_use[pcm] += 1
                    newrow = row
                    overflow = 0
                else:
                    # pop least-used USER row with current count
                    while True:
                        cnt, idx, urow = heapq.heappop(heap)
                        if cnt == user_use[T22.ld_pcm(urow)]:
                            break
                    upcm = T22.ld_pcm(urow)
                    user_use[upcm] += 1
                    heapq.heappush(heap, (user_use[upcm], idx, urow))
                    newrow = urow
                    overflow = 1
                    overflow_total += 1
            s["rows"][slot] = newrow
            metas.append({"slot": slot, "speaker": newrow.get("speaker", ""),
                          "id": newrow["id"], "pcm": T22.ld_pcm(newrow),
                          "replaced_colleague": overflow,
                          "intended_speaker": speaker, "group": "old" if slot < 9 else "new"})
        s["old"] = s["rows"][:9]
        s["new"] = s["rows"][17:21]
        s["cap_meta"] = metas
        meta_all.append(metas)
    col_max_13 = max(col_use.values()) if col_use else 0
    # stats
    stats = {
        "cap": cap, "overflow_slots": overflow_total,
        "colleague_max_uses_13slots": col_max_13,
        "colleague_unique_recordings": len(col_use),
        "colleague_draws_total": sum(col_use.values()),
        "user_draws_total": sum(user_use.values()),
        "user_unique_recordings": len(user_use),
        "user_repeat_rate_draws_per_unique": round(sum(user_use.values()) / len(user_use), 4) if user_use else None,
        "colleague_use_distribution": dict(Counter(col_use.values())),
        "user_use_min": min(user_use.values()) if user_use else None,
        "user_use_max": max(user_use.values()) if user_use else None,
    }
    return out, stats, meta_all


def combined_source_loss(net, groups, ld, device, pw):
    """Mathematically identical to sum of source_loss(old,synth,pair*pw,new)
    but one batched forward/backward. Per-item logits are independent (masked conv +
    packed GRU), so only floating-point summation order differs slightly."""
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
            if T22.conv_len(T) < len(lab) + T22.ctcscore.label_repeats(lab):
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
    total = 0.0
    frames = Counter()
    for j, (kind, f, lab, T, w) in enumerate(items):
        L = T22.conv_len(T)
        lp = logits[j, :L].log_softmax(-1).unsqueeze(1)
        l = torch.nn.functional.ctc_loss(
            lp, torch.tensor([lab], device=device), torch.tensor([L], device=device),
            torch.tensor([len(lab)], device=device), blank=0, reduction="sum", zero_infinity=False)
        total = total + l * w
        frames[kind] += L
    return total, dict(frames)


def actual_peak_including_pair2(streams, colleague_pcm_set):
    cnt = Counter()
    for s in streams:
        for r in s["rows"]:
            p = T22.ld_pcm(r)
            if p in colleague_pcm_set:
                cnt[p] += 1
    return {"peak_total_all_slots": max(cnt.values()) if cnt else 0,
            "unique_colleague_recordings": len(cnt),
            "draws_total": sum(cnt.values()),
            "top5": cnt.most_common(5),
            "distribution": dict(Counter(cnt.values()))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--speaker", required=True, choices=("S01", "S02", "S03", "S04"))
    ap.add_argument("--seed", type=int, default=1401)
    ap.add_argument("--arm", required=True, choices=("C", "D"))
    ap.add_argument("--steps", type=int, default=400)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--out", default=str(HERE / "runs"))
    ap.add_argument("--logdir", default=str(HERE / "logs"))
    ap.add_argument("--cache-dir", default=str(HERE / "featcache"))
    args = ap.parse_args()
    assert args.threads <= 1, "one single-thread local training process at a time for ZCode-A"
    run_id = args.run_id or f"{args.arm}_{args.speaker}_{args.seed}"
    outdir = Path(args.out); logdir = Path(args.logdir)
    outdir.mkdir(parents=True, exist_ok=True); logdir.mkdir(parents=True, exist_ok=True)
    logpath = logdir / f"{run_id}.jsonl"
    if logpath.exists():
        raise SystemExit(f"log exists: {logpath}")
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
    # synth schedule (same for every fold, fixed seed)
    schedule, synth_stats = build_synth_schedule(args.steps, args.seed)
    # 031 BAL real streams + no_tail synth6
    pools = T31.build_speaker_pools(old, new, args.speaker, args.seed)
    bal_streams, bal_stats, bal_meta = T31.apply_balanced(base, pools, args.seed, args.steps)
    c_streams, nt_meta = apply_no_tail(bal_streams, schedule)
    cap_stats = None
    cap_meta = None
    if args.arm == "C":
        streams = c_streams
    else:
        streams, cap_stats, cap_meta = apply_colleague_cap8(c_streams, pools, cap=8)
    # actual peak including pair2 (colleague PCM set from pools excluding USER)
    colleague_pcms = set()
    for sp, rows in pools.items():
        if sp == "USER":
            continue
        for r in rows:
            colleague_pcms.add(r["pcm"])
    peak = actual_peak_including_pair2(streams, colleague_pcms)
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
    # check pair2 slots untouched vs base
    pair_changed = sum(1 for a, b in zip(base, streams)
                       for slot in (15, 16)
                       if (a["rows"][slot]["id"], T22.ld_pcm(a["rows"][slot])) !=
                          (b["rows"][slot]["id"], T22.ld_pcm(b["rows"][slot])))
    if pair_changed:
        raise SystemExit(f"pair slots changed {pair_changed}")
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
                                                 "restarted_per_fold": True, "never_from_other_fold": True},
                              "steps": args.steps, "lr": args.lr, "threads": args.threads,
                              "pipeline_hash": pipe["param_hash"], "positions": 21,
                              "heldout_pcm_leak": leak, "dev98_pcm_leak": devleak,
                              "pair_slots_changed": pair_changed,
                              "synth_schedule": synth_stats, "bal_stats": bal_stats,
                              "cap_stats": cap_stats, "peak_including_pair2": peak},
                         ensure_ascii=False) + "\n")
        for s in streams:
            step = s["step"]
            kf = sum(T22.conv_len(int(T22.feat_of(r, ld).shape[0])) for r in s["krows"])
            mf = sum(T22.conv_len(int(T22.feat_of(r, ld).shape[0])) for r in s["pair"])
            wnum, wden = min(kf, mf), mf
            pw = wnum / wden
            total, frames = combined_source_loss(
                net, (("old", s["old"]), ("synth", s["synth"]), ("pair", s["pair"]), ("new", s["new"])),
                ld, device, pw)
            if frames["pair"] != mf:
                raise SystemExit("pair frames mismatch")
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
                if kind == "synth":
                    rec["qc_status"] = r.get("qc_status", "")
                    rec["qc_notes"] = r.get("qc_notes", "")
                    rec["voice_id"] = r.get("voice_id", r.get("speaker", ""))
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
            if args.arm == "D":
                rec["cap_speakers"] = dict(Counter(m["speaker"] for m in cap_meta[step - 1]))
                rec["overflow_slots_step"] = sum(m["replaced_colleague"] for m in cap_meta[step - 1])
            log.write(json.dumps(rec, ensure_ascii=False) + "\n")
            log.flush()
            if step in (100, 200, 400) or step == args.steps:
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
               "log": str(logpath), "heldout_pcm_leak": leak, "dev98_pcm_leak": devleak,
               "pair_slots_changed": pair_changed,
               "synth_schedule": synth_stats, "bal_stats": bal_stats,
               "cap_stats": cap_stats, "peak_including_pair2": peak}
    (HERE / f"TRAIN32_{run_id}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                                 encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("run_id", "steps", "frames_total", "loss_last",
                                              "wall_s", "weight_sha256_final")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
