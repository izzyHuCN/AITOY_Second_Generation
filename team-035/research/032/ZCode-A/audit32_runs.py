"""032 ZCode-A · independent audit of C/D training runs, schedules, checkpoints and hashes."""
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
sys.path.insert(0, str(HERE))
import train32 as T32  # noqa: E402

FOLDS = ("S01", "S02", "S03", "S04")
ARMS = ("C", "D")
SEED = 1401
STEPS = 400


def jl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8-sig").splitlines() if l.strip()]


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read_csv(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main():
    torch.set_num_threads(1)
    problems = []
    schedule, sched_stats = T32.build_synth_schedule(STEPS, SEED)
    sched_ids = [r["id"] for r in schedule]
    sched_by_V = defaultdict(Counter)
    for r in schedule:
        sched_by_V[r["V"]][r["voice_id"]] += 1
    qc = Counter(r["qc_status"] for r in schedule)
    pairs_final = jl(D / "018" / "ZCode-A" / "pairs_final_018.jsonl")
    runs = {}
    c_done_mtimes, d_done_mtimes = [], []
    for arm in ARMS:
        for sp in FOLDS:
            rid = f"{arm}_{sp}_{SEED}"
            key = rid
            entry = {"ok": True}
            summ_p = HERE / f"TRAIN32_{rid}.json"
            log_p = HERE / "logs" / f"{rid}.jsonl"
            if not summ_p.exists() or not log_p.exists():
                problems.append({"run": rid, "issue": "missing_summary_or_log"})
                entry["ok"] = False
                runs[key] = entry
                continue
            summ = json.loads(summ_p.read_text(encoding="utf-8"))
            ev = jl(log_p)
            starts = [x for x in ev if x.get("event") == "start"]
            steps = [x for x in ev if x.get("event") == "step"]
            if len(starts) != 1 or len(steps) != STEPS:
                problems.append({"run": rid, "issue": "event_counts", "starts": len(starts),
                                 "steps": len(steps)})
                entry["ok"] = False
            if [x["step"] for x in steps] != list(range(1, STEPS + 1)):
                problems.append({"run": rid, "issue": "step_sequence"})
                entry["ok"] = False
            st = starts[0] if starts else {}
            init_ok = (st.get("init_sha256") == T32.X1_SHA and
                       sha_file(T32.X1) == T32.X1_SHA and
                       st.get("parent_weights", {}).get("restarted_per_fold") is True and
                       st.get("parent_weights", {}).get("never_from_other_fold") is True)
            ctl_ok = (st.get("arm") == arm and st.get("heldout") == sp and st.get("seed") == SEED and
                      st.get("steps") == STEPS and st.get("lr") == 1e-4 and st.get("threads") == 1 and
                      st.get("positions") == 21 and st.get("pipeline_hash") == "06ba6c1b4ce7c054")
            leak_ok = (st.get("heldout_pcm_leak") == 0 and st.get("dev98_pcm_leak") == 0 and
                       st.get("pair_slots_changed") == 0)
            if not (init_ok and ctl_ok and leak_ok):
                problems.append({"run": rid, "issue": "start_meta", "init_ok": init_ok,
                                 "ctl_ok": ctl_ok, "leak_ok": leak_ok})
                entry["ok"] = False
            # schedule meta equals recomputed
            if st.get("synth_schedule") != sched_stats:
                problems.append({"run": rid, "issue": "synth_schedule_meta_mismatch"})
                entry["ok"] = False
            # BAL comparison log
            bal_p = D / "031" / "ZCode-A" / "logs" / f"BAL_{sp}_{SEED}.jsonl"
            bal_ev = jl(bal_p)
            bal_steps = [x for x in bal_ev if x.get("event") == "step"]
            if len(bal_steps) != STEPS:
                problems.append({"run": rid, "issue": "bal_log_steps", "n": len(bal_steps)})
                entry["ok"] = False
            # colleague pcm set excluding heldout speaker
            col_pcms = {r["real_pcm_sha256"] for r in pairs_final if r["speaker"] != sp}
            user_pcms = None
            # per-step verification
            synth_mismatch = real_mismatch = pair_mismatch = 0
            oldnew_colleague = Counter()
            col_uses_13 = Counter()
            overflow_steps_total = 0
            all_pcm_counter = Counter()
            null_speaker_nonpair = 0
            c_old_new_compare_fields = 0
            oldnew_colleague_total = 0
            overflow_slots_by_step = []
            for i, (s, b) in enumerate(zip(steps, bal_steps)):
                osamp = s["ordered_samples"]
                bsamp = b["ordered_samples"]
                if len(osamp) != 21 or len(bsamp) != 21:
                    problems.append({"run": rid, "issue": "samples_len", "step": i + 1})
                    entry["ok"] = False
                    continue
                kinds = [x["kind"] for x in osamp]
                if kinds != ["old"] * 9 + ["synth"] * 6 + ["pair"] * 2 + ["new"] * 4:
                    problems.append({"run": rid, "issue": "kinds", "step": i + 1})
                    entry["ok"] = False
                # synth slots equal deterministic schedule
                for j in range(6):
                    if osamp[9 + j]["id"] != sched_ids[i * 6 + j]:
                        synth_mismatch += 1
                    if osamp[9 + j]["kind"] != "synth":
                        synth_mismatch += 1
                # pair slots unchanged vs BAL
                for slot in (15, 16):
                    if (osamp[slot]["id"], osamp[slot]["pcm_sha256"], osamp[slot]["speaker"]) != \
                       (bsamp[slot]["id"], bsamp[slot]["pcm_sha256"], bsamp[slot]["speaker"]):
                        pair_mismatch += 1
                if arm == "C":
                    for slot in list(range(0, 9)) + [17, 18, 19, 20]:
                        if (osamp[slot]["id"], osamp[slot]["pcm_sha256"], osamp[slot]["speaker"]) != \
                           (bsamp[slot]["id"], bsamp[slot]["pcm_sha256"], bsamp[slot]["speaker"]):
                            real_mismatch += 1
                else:
                    # D: verify speaker/pcm identity; replaced colleague slots become USER
                    for slot in list(range(0, 9)) + [17, 18, 19, 20]:
                        o, bb = osamp[slot], bsamp[slot]
                        if o["speaker"] == "USER":
                            if o["pcm_sha256"] in col_pcms:
                                problems.append({"run": rid, "issue": "user_slot_is_colleague",
                                                 "step": i + 1, "slot": slot})
                        elif bb["speaker"] == "USER":
                            problems.append({"run": rid, "issue": "colleague_from_user_slot",
                                             "step": i + 1, "slot": slot})
                        # user rows must come from USER pool (pcm not in colleague set already checked);
                        # if not replaced, must equal BAL slot
                        if (not (o["speaker"] == "USER" and bb["speaker"] != "USER")):
                            if (o["id"], o["pcm_sha256"], o["speaker"]) != \
                               (bb["id"], bb["pcm_sha256"], bb["speaker"]):
                                real_mismatch += 1
                    # count per-step colleague uses in 13 slots
                    for slot in list(range(0, 9)) + list(range(17, 21)):
                        o = osamp[slot]
                        if o["speaker"] != "USER":
                            oldnew_colleague[o["pcm_sha256"]] += 1
                            col_uses_13[o["pcm_sha256"]] += 1
                            oldnew_colleague_total += 1
                    overflow_slots_by_step.append(s.get("overflow_slots_step"))
                    overflow_steps_total += int(s.get("overflow_slots_step", 0))
                # count all-slots PCM occurrences (for peak incl pair2)
                for x in osamp:
                    all_pcm_counter[x["pcm_sha256"]] += 1
                if i == 0:
                    pass
            if synth_mismatch or real_mismatch or pair_mismatch:
                problems.append({"run": rid, "issue": "slot_mismatch", "synth": synth_mismatch,
                                 "real": real_mismatch, "pair": pair_mismatch})
                entry["ok"] = False
            entry.update({"synth_mismatch": synth_mismatch, "real_mismatch": real_mismatch,
                          "pair_mismatch": pair_mismatch})
            if arm == "D":
                cap_s = summ.get("cap_stats") or {}
                col_cap = cap_s.get("cap", 8)
                col_max = max(col_uses_13.values()) if col_uses_13 else 0
                col_peak_all = max((all_pcm_counter[p] for p in col_pcms), default=0)
                peak_s = summ.get("peak_including_pair2") or {}
                # colleague recordings used in D equal oldnew_colleague keys? (may include pairs)
                cap_ok = (col_max <= col_cap and
                          col_max == cap_s.get("colleague_max_uses_13slots") and
                          overflow_steps_total == cap_s.get("overflow_slots") and
                          sum(col_uses_13.values()) == cap_s.get("colleague_draws_total") and
                          sum(col_uses_13.values()) + (5200 - sum(col_uses_13.values())) == 5200)
                user_draws = 5200 - sum(col_uses_13.values())
                cap_ok = cap_ok and (cap_s.get("user_draws_total") == user_draws) and \
                    (peak_s.get("peak_total_all_slots") == col_peak_all)
                if not cap_ok:
                    problems.append({"run": rid, "issue": "cap_audit", "col_max": col_max,
                                     "cap": col_cap, "col_draws": sum(col_uses_13.values()),
                                     "col_cap_stats": cap_s, "peak_from_log": col_peak_all,
                                     "peak_summary": peak_s})
                    entry["ok"] = False
                entry["cap"] = {"colleague_max_uses_13slots": col_max,
                                "colleague_draws": sum(col_uses_13.values()),
                                "user_draws": user_draws,
                                "overflow_slots_log": overflow_steps_total,
                                "peak_including_pair2_log": col_peak_all,
                                "peak_including_pair2_summary": peak_s.get("peak_total_all_slots"),
                                "user_unique_recordings": cap_s.get("user_unique_recordings"),
                                "user_use_min": cap_s.get("user_use_min"),
                                "user_use_max": cap_s.get("user_use_max")}
            # checkpoints
            ck_ok = True
            ck_info = {}
            for step in (100, 200, 400):
                p = HERE / "runs" / f"{rid}_s{step}.pt"
                if not p.exists():
                    problems.append({"run": rid, "issue": "missing_ckpt", "step": step})
                    ck_ok = False
                    continue
                ck = torch.load(str(p), map_location="cpu", weights_only=True)
                srec = steps[step - 1] if len(steps) >= step else {}
                # verify weight hash by reconstructing model
                net = T32.T22.M.build("x1_109k")
                net.load_state_dict(ck["model"], strict=True)
                wsha = T32.weight_sha(net)
                meta_ok = (ck.get("weight_sha256") == wsha == srec.get("weight_sha256") and
                           ck.get("init_sha256") == T32.X1_SHA and ck.get("steps") == step and
                           ck.get("arm") == arm and ck.get("speaker") == sp and ck.get("seed") == SEED)
                if step == 400:
                    meta_ok = meta_ok and (summ.get("weight_sha256_final") == wsha)
                if not meta_ok:
                    problems.append({"run": rid, "issue": "ckpt_meta", "step": step})
                    ck_ok = False
                ck_info[str(step)] = {"file_sha256": sha_file(p), "weight_sha256": wsha,
                                      "bytes": p.stat().st_size}
            entry["ckpts"] = ck_info
            if not ck_ok:
                entry["ok"] = False
            # summary checks
            if summ.get("steps") != STEPS or summ.get("threads") != 1 or \
               summ.get("init_sha256") != T32.X1_SHA or summ.get("heldout_pcm_leak") != 0 or \
               summ.get("dev98_pcm_leak") != 0 or summ.get("pair_slots_changed") != 0:
                problems.append({"run": rid, "issue": "summary_meta"})
                entry["ok"] = False
            if summ.get("synth_schedule") != sched_stats:
                problems.append({"run": rid, "issue": "summary_synth_schedule"})
                entry["ok"] = False
            if arm == "C":
                bstats = summ.get("bal_stats")
                # compare bal meta with 031 summary? 031 log start has bal_stats
                bstart = next((x for x in bal_ev if x.get("event") == "start"), {})
                if bstats != bstart.get("bal_stats"):
                    problems.append({"run": rid, "issue": "bal_stats_mismatch"})
                    entry["ok"] = False
            (c_done_mtimes if arm == "C" else d_done_mtimes).append(summ_p.stat().st_mtime)
            entry["wall_s"] = summ.get("wall_s")
            entry["frames_total"] = summ.get("frames_total")
            entry["loss_first"] = summ.get("loss_first")
            entry["loss_last"] = summ.get("loss_last")
            runs[key] = entry
    if len(c_done_mtimes) == 4 and len(d_done_mtimes) == 4:
        if max(c_done_mtimes) > min(d_done_mtimes):
            problems.append({"issue": "D_started_before_C_all_done"})
    out = {"task": "032 ZCode-A", "kind": "audit32_runs",
           "folds": list(FOLDS), "arms": list(ARMS), "seed": SEED, "steps": STEPS,
           "x1_sha256": T32.X1_SHA,
           "synth_schedule_stats": sched_stats,
           "schedule_first_2000_target_coverage": {
               "targets": len(sched_by_V),
               "min_slots_per_target": min(sum(v.values()) for v in sched_by_V.values()),
               "max_slots_per_target": max(sum(v.values()) for v in sched_by_V.values()),
               "single_voice_targets": sum(1 for v in sched_by_V.values() if len(v) == 1)},
           "runs": runs, "problems": problems, "all_ok": not problems}
    (HERE / "AUDIT32_RUNS.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                             encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "problems": problems[:5],
                      "n_problems": len(problems),
                      "runs_ok": {k: v["ok"] for k, v in runs.items()}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
