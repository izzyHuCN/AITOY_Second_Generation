"""034 ZCode-A · audit all four F5000-specialized folds: same 032 C stream, parent
F5000 only change, optimizer reset, length-aware assertions, checkpoints 50/100/200/400,
trainable slots / real loss frames, heldout speaker isolation."""
import hashlib
import json
import sys
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common34 as C  # noqa: E402

FOLDS = ("S01", "S02", "S03", "S04")
CKPT_STEPS = (50, 100, 200, 400)
ORDER = ("S02", "S04", "S01", "S03")


def main():
    torch.set_num_threads(1)
    problems = []
    # F5000 audit and replay
    f5a = json.loads((HERE / "F5000_AUDIT_034.json").read_text(encoding="utf-8"))
    if not f5a.get("all_ok"):
        problems.append({"issue": "f5000_audit_not_ok"})
    rep = json.loads((HERE / "REPLAY_F5000_034.json").read_text(encoding="utf-8"))
    if not rep.get("all_ok") or rep.get("target4_hit") != 471:
        problems.append({"issue": "f5000_replay_not_ok", "target4_hit": rep.get("target4_hit")})
    runs = {}
    final_shas = {}
    for sp in FOLDS:
        rid = f"F5_{sp}_1401"
        entry = {"ok": True}
        sp_path = HERE / f"TRAIN34_{rid}.json"
        log_path = HERE / "logs" / f"{rid}.jsonl"
        if not sp_path.exists() or not log_path.exists():
            problems.append({"run": rid, "issue": "missing_summary_or_log"})
            entry["ok"] = False
            runs[rid] = entry
            continue
        summ = json.loads(sp_path.read_text(encoding="utf-8"))
        ev = C.jl(log_path)
        starts = [x for x in ev if x.get("event") == "start"]
        steps = [x for x in ev if x.get("event") == "step"]
        if len(starts) != 1 or len(steps) != 400:
            problems.append({"run": rid, "issue": "event_counts", "starts": len(starts),
                             "steps": len(steps)})
            entry["ok"] = False
        if [x["step"] for x in steps] != list(range(1, 401)):
            problems.append({"run": rid, "issue": "step_sequence"})
            entry["ok"] = False
        st = starts[0] if starts else {}
        meta_ok = (st.get("parent_file_sha256") == C.F5000_FILE_SHA and
                   st.get("parent_weight_sha256") == C.F5000_WEIGHT_SHA and
                   st.get("parent_step") == 5000 and
                   st.get("optimizer_reset") is True and st.get("optimizer_state_loaded") is False and
                   st.get("parent_weights", {}).get("never_from_x1") is True and
                   st.get("parent_weights", {}).get("never_from_p500") is True and
                   st.get("parent_weights", {}).get("restarted_per_fold") is True and
                   st.get("parent_weights", {}).get("never_from_other_fold") is True and
                   st.get("model_cfg", {}).get("params") == 109629 and
                   st.get("model_cfg", {}).get("strides") == [2, 1] and
                   st.get("length_aware") is True and
                   st.get("same_stream_032C", {}).get("same_as_032C") is True and
                   st.get("same_stream_032C", {}).get("mismatch") == 0 and
                   st.get("heldout_pcm_leak") == 0 and st.get("dev98_pcm_leak") == 0 and
                   st.get("steps") == 400 and st.get("lr") == 1e-4 and st.get("threads") == 1 and
                   st.get("pipeline_hash") == C.PIPE_HASH and st.get("positions") == 21)
        if not meta_ok:
            problems.append({"run": rid, "issue": "start_meta"})
            entry["ok"] = False
        # speaker access: heldout speaker must not appear in training old/new/synth colleague draws
        # bal_stats draws keys should exclude heldout; pair/other speakers checked via 032 stream digest
        bal = st.get("bal_stats", {})
        heldout_in_bal = sp in bal.get("per_speaker_draws", {})
        if heldout_in_bal:
            problems.append({"run": rid, "issue": "heldout_in_bal", "speaker": sp})
            entry["ok"] = False
        ref = {int(x["step"]): x for x in C.jl(C.D / "032" / "ZCode-A" / "logs" / f"C_{sp}_1401.jsonl")
               if x.get("event") == "step"}
        stream_mis = frame_mis = pw_mis = kind_mis = order_mis = three_mis = 0
        sha_chain_bad = grad_missing = 0
        wsha = None
        trainable_total = 0
        skipped_total = 0
        loss_frames = 0
        src_total = {k: 0 for k in ("old", "synth", "pair", "new")}
        for r in steps:
            step = r["step"]
            if r["batch_digest"] != ref[step]["batch_digest"]:
                stream_mis += 1
            if r["frames_by_source"] != ref[step]["frames_by_source"]:
                frame_mis += 1
            if (r["pair_weight_num"], r["pair_weight_den"]) != (int(ref[step]["pair_weight_num"]), int(ref[step]["pair_weight_den"])):
                pw_mis += 1
            osamp = r["ordered_samples"]
            if len(osamp) != 21 or [x["kind"] for x in osamp] != ["old"] * 9 + ["synth"] * 6 + ["pair"] * 2 + ["new"] * 4:
                kind_mis += 1
            dig = hashlib.sha256(json.dumps(
                [[x["kind"], x["id"], x["pcm_sha256"], x["speaker"]] for x in osamp],
                separators=(",", ":")).encode()).hexdigest()
            if dig != r["batch_digest"]:
                order_mis += 1
            ta = r.get("three_way_asserts", {})
            if ta.get("mismatches", 1) != 0 or ta.get("len_checks", 0) <= 0 or \
               ta.get("logits_checks", 0) <= 0 or ta.get("ctc_length_checks", 0) <= 0:
                three_mis += 1
            if int(r["trainable_items"]) + int(r["skipped_items"]) != 21:
                kind_mis += 1
            trainable_total += int(r["trainable_items"])
            skipped_total += int(r["skipped_items"])
            loss_frames += sum(int(v) for v in r["frames_by_source"].values())
            for k in src_total:
                src_total[k] += int(r["frames_by_source"][k])
            if r.get("grad_groups_l2") is None:
                grad_missing += 1
            wsha = r["weight_sha256"]
        if wsha != summ.get("weight_sha256_final"):
            sha_chain_bad += 1
        if any((stream_mis, frame_mis, pw_mis, kind_mis, order_mis, three_mis,
                grad_missing, sha_chain_bad)):
            problems.append({"run": rid, "issue": "step_audit", "stream_mis": stream_mis,
                             "frame_mis": frame_mis, "pw_mis": pw_mis, "kind_mis": kind_mis,
                             "order_mis": order_mis, "three_mis": three_mis,
                             "grad_missing": grad_missing, "sha_chain_bad": sha_chain_bad})
            entry["ok"] = False
        # checkpoints
        ck_info = {}
        ck_bad = 0
        f5weight_ck = None
        for step in CKPT_STEPS:
            p = HERE / "runs" / f"{rid}_s{step}.pt"
            if not p.exists():
                problems.append({"run": rid, "issue": "missing_ckpt", "step": step})
                ck_bad += 1
                continue
            ck = torch.load(str(p), map_location="cpu", weights_only=True)
            net = C.build_narrow()
            net.load_state_dict(ck["model"], strict=True)
            wsh = C.weight_sha(net)
            step_rec = steps[step - 1]
            ok = (ck.get("weight_sha256") == wsh == step_rec["weight_sha256"] and
                  ck.get("parent_weight_sha256") == C.F5000_WEIGHT_SHA and
                  ck.get("parent_file_sha256") == C.F5000_FILE_SHA and
                  ck.get("parent_step") == 5000 and ck.get("optimizer_reset") is True and
                  ck.get("steps") == step and ck.get("speaker") == sp and ck.get("seed") == 1401 and
                  ck.get("params") == 109629 and ck.get("strides") == [2, 1])
            if step == 400:
                ok = ok and ck.get("weight_sha256") == summ.get("weight_sha256_final")
            if not ok or wsh == C.F5000_WEIGHT_SHA:
                ck_bad += 1
            ck_info[str(step)] = {"file_sha256": C.sha_file(p), "weight_sha256": wsh,
                                  "bytes": p.stat().st_size}
            if step == 400:
                f5weight_ck = wsh
                final_shas[sp] = wsh
        if ck_bad:
            problems.append({"run": rid, "issue": "ckpt_audit", "bad": ck_bad})
            entry["ok"] = False
        sum_ok = (summ.get("steps") == 400 and summ.get("parent_weight_sha256") == C.F5000_WEIGHT_SHA and
                  summ.get("optimizer_reset") is True and
                  summ.get("heldout_pcm_leak") == 0 and summ.get("dev98_pcm_leak") == 0 and
                  summ.get("same_stream_032C", {}).get("same_as_032C") is True and
                  summ.get("model_cfg", {}).get("params") == 109629 and
                  summ.get("three_way_asserts", {}).get("mismatches") == 0 and
                  summ.get("frames_total") == loss_frames and
                  summ.get("trainable_items_total") == trainable_total and
                  summ.get("skipped_items_total") == skipped_total and
                  summ.get("total_slots") == 8400 and
                  trainable_total + skipped_total == 8400)
        if not sum_ok:
            problems.append({"run": rid, "issue": "summary_meta"})
            entry["ok"] = False
        entry.update({"wall_s": summ.get("wall_s"), "setup_wall_s": summ.get("setup_wall_s"),
                      "frames_total": summ.get("frames_total"), "loss_first": summ.get("loss_first"),
                      "loss_last": summ.get("loss_last"), "at_steps": summ.get("at_steps"),
                      "letter_training_batch_all_steps": summ.get("letter_training_batch_all_steps"),
                      "three_way_asserts": summ.get("three_way_asserts"),
                      "peak_working_set_mb": summ.get("peak_working_set_mb"),
                      "trainable_items_total": trainable_total, "skipped_items_total": skipped_total,
                      "total_slots": summ.get("total_slots"), "loss_frames_total": loss_frames,
                      "frames_by_source_total": src_total,
                      "heldout_speaker_in_bal": heldout_in_bal,
                      "bal_stats_draws": bal.get("per_speaker_draws"),
                      "bal_stats_unique": bal.get("per_speaker_unique_recordings"),
                      "bal_stats_repeat": bal.get("per_speaker_repeat_rate_draws_per_unique"),
                      "ckpts": ck_info, "step_audit": {
                          "stream_mis": stream_mis, "frame_mis": frame_mis, "pw_mis": pw_mis,
                          "kind_mis": kind_mis, "order_mis": order_mis, "three_mis": three_mis,
                          "grad_missing": grad_missing, "sha_chain_bad": sha_chain_bad}})
        runs[rid] = entry
    # all final weights distinct and differ from F5000
    if len(set(final_shas.values())) != len(final_shas):
        problems.append({"issue": "duplicate_fold_final_weights"})
    if C.F5000_WEIGHT_SHA in set(final_shas.values()):
        problems.append({"issue": "fold_final_equals_f5000"})
    # training order from summary mtimes S02<S04<S01<S03
    if all((HERE / f"TRAIN34_F5_{sp}_1401.json").exists() for sp in FOLDS):
        ts = {sp: (HERE / f"TRAIN34_F5_{sp}_1401.json").stat().st_mtime for sp in FOLDS}
        order_actual = sorted(FOLDS, key=lambda s: ts[s])
        if tuple(order_actual) != ORDER:
            problems.append({"issue": "training_order", "actual": order_actual, "expected": list(ORDER)})
    else:
        order_actual = None
    out = {"task": "034 ZCode-A", "kind": "audit34_runs", "folds": list(FOLDS),
           "ckpt_steps": list(CKPT_STEPS), "training_order_expected": list(ORDER),
           "training_order_actual": order_actual,
           "f5000_file_sha256": C.F5000_FILE_SHA, "f5000_weight_sha256": C.F5000_WEIGHT_SHA,
           "f5000_audit_all_ok": f5a.get("all_ok"), "replay_all_ok": rep.get("all_ok"),
           "replay_target4_hit": rep.get("target4_hit"),
           "runs": runs, "problems": problems, "all_ok": not problems}
    (HERE / "AUDIT34_RUNS.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                             encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "n_problems": len(problems),
                      "runs_ok": {k: v["ok"] for k, v in runs.items()},
                      "order": order_actual, "problems": problems[:5]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
