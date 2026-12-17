"""035 ZCode-A · audit supplemental fixed-ratio public replay runs."""
import hashlib
import json
import sys
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common35 as C  # noqa: E402

FOLDS = ("S01", "S02", "S03", "S04")
CKPT_STEPS = (50, 100, 200, 400)
ORDER = ("S04", "S01", "S02", "S03")


def main():
    torch.set_num_threads(1)
    problems = []
    pref = json.loads((HERE / "PUBLIC_PREFETCH_035.json").read_text(encoding="utf-8"))
    if not pref.get("all_ok"):
        problems.append({"issue": "public_prefetch_not_ok"})
    # schedule from train35_pub
    import train35_pub as TP
    sched, meta = TP.build_public_schedule(400, 2, 1401)
    train_rows = C.csvrows(C.D / "032_总控验收" / "public33" / "train.csv")
    train_ids = {r["sample_id"] for r in train_rows}
    sched_ids = [r["sample_id"] for r in sched]
    sched_pcm = {r["pcm"] for r in sched}
    if len(sched) != 800 or len(set(sched_ids)) != 800 or not set(sched_ids) <= train_ids:
        problems.append({"issue": "schedule_identity", "n": len(sched), "unique": len(set(sched_ids))})
    # check public audio hashes disjoint from private training/eval PCMs
    priv = set()
    for r in C.jl(C.D / "016_总控验收" / "local_train.jsonl"):
        priv.add(r["pcm_sha256"])
    for r in C.jl(C.D / "zcode-training-010" / "BATCH_009_V2.jsonl"):
        priv.add(r["sha256"])
    for r in C.jl(C.D / "018" / "ZCode-A" / "pairs_final_018.jsonl"):
        priv.add(r["real_pcm_sha256"])
        priv.add(r["synth_pcm_sha256"])
    for fn in ("train_candidate.csv", "dev.csv"):
        for r in C.csvrows(C.D / "018_录音预审" / fn):
            priv.add(r["pcm_sha256"])
    overlap = sorted(sched_pcm & priv)
    if overlap:
        problems.append({"issue": "public_private_pcm_overlap", "n": len(overlap)})
    # verify split isolation in public33 split.json
    split = json.loads((C.D / "032_总控验收" / "public33" / "split.json").read_text(encoding="utf-8"))
    tr_ids = set(split.get("train_sample_ids", []))
    va_ids = set(split.get("val_sample_ids", []) or split.get("dev_sample_ids", []))
    split_ok = set(sched_ids) <= tr_ids and not (tr_ids & va_ids)
    if not split_ok:
        problems.append({"issue": "public_split_scope"})
    runs = {}
    final_shas = {}
    for sp in FOLDS:
        rid = f"F20P_{sp}_1401"
        entry = {"ok": True}
        sp_path = HERE / f"TRAIN35PUB_{rid}.json"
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
        if len(starts) != 1 or len(steps) != 400 or [x["step"] for x in steps] != list(range(1, 401)):
            problems.append({"run": rid, "issue": "event_counts", "starts": len(starts), "steps": len(steps)})
            entry["ok"] = False
        st = starts[0] if starts else {}
        meta_ok = (st.get("parent_file_sha256") == C.F20000_FILE_SHA and
                   st.get("parent_state_sha256") == C.F20000_STATE_SHA and
                   st.get("optimizer_reset") is True and st.get("optimizer_state_loaded") is False and
                   st.get("task_slots") == 21 and st.get("public_slots_per_step") == 2 and
                   st.get("positions") == 23 and
                   st.get("public_schedule", {}).get("schedule_sha256") == meta["schedule_sha256"] and
                   st.get("public_schedule", {}).get("total_draws") == 800 and
                   st.get("same_stream_032C", {}).get("same_as_032C") is True and
                   st.get("same_stream_032C", {}).get("mismatch") == 0 and
                   st.get("heldout_pcm_leak") == 0 and st.get("dev98_pcm_leak") == 0 and
                   st.get("steps") == 400 and st.get("lr") == 1e-4 and st.get("threads") == 1 and
                   st.get("pipeline_hash") == C.PIPE_HASH)
        if not meta_ok:
            problems.append({"run": rid, "issue": "start_meta"})
            entry["ok"] = False
        ref = {int(x["step"]): x for x in C.jl(C.D / "032" / "ZCode-A" / "logs" / f"C_{sp}_1401.jsonl")
               if x.get("event") == "step"}
        task_mis = frame_mis = pub_mis = total_mis = three_mis = 0
        sha_bad = 0
        wsha = None
        trainable_total = skipped_total = 0
        loss_frames = 0
        pub_frames_total = 0
        for r in steps:
            step = r["step"]
            if r["task_batch_digest"] != ref[step]["batch_digest"]:
                task_mis += 1
            if r["task_frames_by_source"] != ref[step]["frames_by_source"]:
                frame_mis += 1
            pubs = r.get("public_samples", [])
            if len(pubs) != 2 or not all(p["sample_id"] in train_ids for p in pubs):
                pub_mis += 1
            if int(r["trainable_items"]) + int(r["skipped_items"]) != 23:
                total_mis += 1
            trainable_total += int(r["trainable_items"]); skipped_total += int(r["skipped_items"])
            fr = r["frames_by_source"]
            if int(fr.get("pub", 0)) <= 0:
                pub_mis += 1
            pub_frames_total += int(fr.get("pub", 0))
            loss_frames += sum(int(v) for v in fr.values())
            ta = r.get("three_way_asserts", {})
            if ta.get("mismatches", 1) != 0 or ta.get("len_checks", 0) <= 0 or \
               ta.get("logits_checks", 0) <= 0 or ta.get("ctc_length_checks", 0) <= 0:
                three_mis += 1
            wsha = r["weight_sha256"]
        if wsha != summ.get("weight_sha256_final"):
            sha_bad += 1
        if any((task_mis, frame_mis, pub_mis, total_mis, three_mis, sha_bad)):
            problems.append({"run": rid, "issue": "step_audit", "task_mis": task_mis,
                             "frame_mis": frame_mis, "pub_mis": pub_mis, "total_mis": total_mis,
                             "three_mis": three_mis, "sha_bad": sha_bad})
            entry["ok"] = False
        ck_info = {}
        ck_bad = 0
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
                  ck.get("parent_state_sha256") == C.F20000_STATE_SHA and
                  ck.get("public_slots_per_step") == 2 and
                  ck.get("public_schedule_sha256") == meta["schedule_sha256"] and
                  ck.get("steps") == step and ck.get("speaker") == sp and ck.get("seed") == 1401 and
                  ck.get("params") == 109629 and ck.get("strides") == [2, 1])
            if step == 400:
                ok = ok and ck.get("weight_sha256") == summ.get("weight_sha256_final")
            if not ok or wsh == C.F20000_STATE_SHA:
                ck_bad += 1
            ck_info[str(step)] = {"file_sha256": C.sha_file(p), "weight_sha256": wsh,
                                  "bytes": p.stat().st_size}
            if step == 400:
                final_shas[sp] = wsh
        if ck_bad:
            problems.append({"run": rid, "issue": "ckpt_audit", "bad": ck_bad})
            entry["ok"] = False
        sum_ok = (summ.get("steps") == 400 and summ.get("parent_state_sha256") == C.F20000_STATE_SHA and
                  summ.get("same_stream_032C", {}).get("same_as_032C") is True and
                  summ.get("three_way_asserts", {}).get("mismatches") == 0 and
                  summ.get("frames_total") == loss_frames and
                  summ.get("trainable_items_total") == trainable_total and
                  summ.get("skipped_items_total") == skipped_total and
                  summ.get("total_slots") == 400 * 23)
        if not sum_ok:
            problems.append({"run": rid, "issue": "summary_meta"})
            entry["ok"] = False
        entry.update({"wall_s": summ.get("wall_s"), "frames_total": loss_frames,
                      "frames_by_source_total": summ.get("frames_by_source_total"),
                      "public_frames_total": pub_frames_total,
                      "trainable_items_total": trainable_total, "skipped_items_total": skipped_total,
                      "total_slots": summ.get("total_slots"), "loss_first": summ.get("loss_first"),
                      "loss_last": summ.get("loss_last"), "at_steps": summ.get("at_steps"),
                      "three_way_asserts": summ.get("three_way_asserts"),
                      "peak_working_set_mb": summ.get("peak_working_set_mb"),
                      "ckpts": ck_info, "step_audit": {"task_mis": task_mis, "frame_mis": frame_mis,
                                                        "pub_mis": pub_mis, "total_mis": total_mis,
                                                        "three_mis": three_mis, "sha_bad": sha_bad}})
        runs[rid] = entry
    if len(set(final_shas.values())) != len(final_shas):
        problems.append({"issue": "duplicate_fold_final_weights"})
    if C.F20000_STATE_SHA in set(final_shas.values()):
        problems.append({"issue": "fold_final_equals_f20000"})
    if all((HERE / f"TRAIN35PUB_F20P_{sp}_1401.json").exists() for sp in FOLDS):
        ts = {sp: (HERE / f"TRAIN35PUB_F20P_{sp}_1401.json").stat().st_mtime for sp in FOLDS}
        order_actual = sorted(FOLDS, key=lambda s: ts[s])
        if tuple(order_actual) != ORDER:
            problems.append({"issue": "training_order", "actual": order_actual})
    else:
        order_actual = None
    out = {"task": "035 ZCode-A", "kind": "audit35_pub", "folds": list(FOLDS),
           "schedule": meta, "public_prefetch_all_ok": pref.get("all_ok"),
           "public_private_pcm_overlap": len(overlap), "public_split_scope_ok": split_ok,
           "training_order_actual": order_actual, "runs": runs,
           "problems": problems, "all_ok": not problems}
    (HERE / "AUDIT35_PUB.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                           encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "n_problems": len(problems),
                      "runs_ok": {k: v["ok"] for k, v in runs.items()},
                      "order": order_actual, "overlap": len(overlap),
                      "problems": problems[:5]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
