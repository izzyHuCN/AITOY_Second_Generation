"""033 ZCode-A · independent audit of wide H96 training runs, embedding parent,
same-stream 032 C identity, checkpoints, gradient/letter/length assertions."""
import csv
import hashlib
import json
import sys
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common33 as C  # noqa: E402

FOLDS = ("S02", "S04")
STEPS = (100, 200, 400)


def jl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8-sig").splitlines() if l.strip()]


def new_connect_delta_norm(sd, init):
    tot = 0.0
    for name in sd:
        if name.startswith("conv") or name == "fc.bias":
            continue
        if name.startswith("fc.weight"):
            d = torch.cat([sd[name][:, 64:96] - init[name][:, 64:96],
                           sd[name][:, 160:192] - init[name][:, 160:192]], dim=1)
        elif name.startswith("gru.weight_ih"):
            d = torch.cat([(sd[name][gate * 96 + 64:gate * 96 + 96] -
                            init[name][gate * 96 + 64:gate * 96 + 96]).reshape(-1) for gate in range(3)])
        elif name.startswith("gru.weight_hh"):
            d = torch.cat([torch.cat([
                (sd[name][gate * 96:gate * 96 + 64, 64:] - init[name][gate * 96:gate * 96 + 64, 64:]).reshape(-1),
                (sd[name][gate * 96 + 64:gate * 96 + 96, :] - init[name][gate * 96 + 64:gate * 96 + 96, :]).reshape(-1)])
                for gate in range(3)])
        elif name.startswith("gru.bias"):
            d = torch.cat([(sd[name][gate * 96 + 64:gate * 96 + 96] -
                            init[name][gate * 96 + 64:gate * 96 + 96]) for gate in range(3)])
        else:
            raise KeyError(name)
        tot += float(d.pow(2).sum())
    return tot ** 0.5


def main():
    torch.set_num_threads(1)
    problems = []
    embed = json.loads((HERE / "EMBED_ALIGNMENT_033.json").read_text(encoding="utf-8"))
    if not embed.get("all_ok"):
        problems.append({"issue": "embed_alignment_not_ok"})
    # recompute canonical wide init
    init_net, init_meta = C.embed_x1_into_wide(seed=1401)
    init_state = {k: v.clone() for k, v in init_net.state_dict().items()}
    init_sha = C.weight_sha(init_net)
    runs = {}
    for sp in FOLDS:
        rid = f"W_{sp}_1401"
        entry = {"ok": True}
        sp_path = HERE / f"TRAIN33_{rid}.json"
        log_path = HERE / "logs" / f"{rid}.jsonl"
        if not sp_path.exists() or not log_path.exists():
            problems.append({"run": rid, "issue": "missing_summary_or_log"})
            entry["ok"] = False
            runs[rid] = entry
            continue
        summ = json.loads(sp_path.read_text(encoding="utf-8"))
        ev = jl(log_path)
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
        meta_ok = (st.get("init_sha256") == C.X1_SHA and C.sha_file(C.X1) == C.X1_SHA and
                   st.get("embed_meta", {}).get("wide_init_weight_sha256") == init_sha and
                   st.get("model_cfg") == init_meta["wide_cfg"] and
                   st.get("parent_weights", {}).get("never_from_p500") is True and
                   st.get("parent_weights", {}).get("restarted_per_fold") is True and
                   st.get("parent_weights", {}).get("never_from_other_fold") is True and
                   st.get("same_stream_032C", {}).get("same_as_032C") is True and
                   st.get("same_stream_032C", {}).get("mismatch") == 0 and
                   st.get("heldout_pcm_leak") == 0 and st.get("dev98_pcm_leak") == 0 and
                   st.get("steps") == 400 and st.get("lr") == 1e-4 and st.get("threads") == 1 and
                   st.get("pipeline_hash") == C.PIPE_HASH)
        if not meta_ok:
            problems.append({"run": rid, "issue": "start_meta"})
            entry["ok"] = False
        # compare stored log vs 032 C log per step
        ref = {int(x["step"]): x for x in jl(C.D / "032" / "ZCode-A" / "logs" / f"C_{sp}_1401.jsonl")
               if x.get("event") == "step"}
        stream_mis = 0
        frame_mis = 0
        pw_mis = 0
        kind_mis = 0
        order_mis = 0
        letter_frames_mis = 0
        grad_missing = 0
        three_mis = 0
        sha_chain_bad = 0
        wsha = None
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
            # digest consistency with ordered_samples
            dig = hashlib.sha256(json.dumps(
                [[x["kind"], x["id"], x["pcm_sha256"], x["speaker"]] for x in osamp],
                separators=(",", ":")).encode()).hexdigest()
            if dig != r["batch_digest"]:
                order_mis += 1
            ta = r.get("three_way_asserts", {})
            if ta.get("mismatches", 1) != 0 or ta.get("len_checks", 0) <= 0 or \
               ta.get("logits_checks", 0) <= 0 or ta.get("ctc_length_checks", 0) <= 0:
                three_mis += 1
            lr_ = r.get("letter", {})
            if lr_.get("train_frames", 0) <= 0 or lr_.get("train_letter_frame_rate", -1) < 0:
                letter_frames_mis += 1
            g = r.get("grad_norm_new_connect_l2")
            if g is None or g < 0:
                grad_missing += 1
            wsha = r["weight_sha256"]
        if wsha != summ.get("weight_sha256_final"):
            sha_chain_bad += 1
        if any((stream_mis, frame_mis, pw_mis, kind_mis, order_mis, three_mis,
                letter_frames_mis, grad_missing, sha_chain_bad)):
            problems.append({"run": rid, "issue": "step_audit", "stream_mis": stream_mis,
                             "frame_mis": frame_mis, "pw_mis": pw_mis, "kind_mis": kind_mis,
                             "order_mis": order_mis, "three_mis": three_mis,
                             "letter_mis": letter_frames_mis, "grad_missing": grad_missing,
                             "sha_chain_bad": sha_chain_bad})
            entry["ok"] = False
        # checkpoint audit
        ck_info = {}
        ck_bad = 0
        for step in STEPS:
            p = HERE / "runs" / f"{rid}_s{step}.pt"
            if not p.exists():
                problems.append({"run": rid, "issue": "missing_ckpt", "step": step})
                ck_bad += 1
                continue
            ck = torch.load(str(p), map_location="cpu", weights_only=True)
            net = C.build_wide()
            net.load_state_dict(ck["model"], strict=True)
            wsh = C.weight_sha(net)
            step_rec = steps[step - 1]
            ok = (ck.get("weight_sha256") == wsh == step_rec["weight_sha256"] and
                  ck.get("init_sha256") == C.X1_SHA and
                  ck.get("wide_init_weight_sha256") == init_sha and
                  ck.get("steps") == step and ck.get("speaker") == sp and ck.get("seed") == 1401 and
                  ck.get("params") == 161021 and ck.get("strides") == [2, 1] and
                  ck.get("arch") == C.WIDE_ARCH)
            if step == 400:
                ok = ok and ck.get("weight_sha256") == summ.get("weight_sha256_final")
            delta = new_connect_delta_norm(ck["model"], init_state)
            new_fc_norm = float(torch.cat([ck["model"]["fc.weight"][:, 64:96],
                                           ck["model"]["fc.weight"][:, 160:192]], dim=1).abs().max())
            if not ok or delta <= 0 or new_fc_norm <= 0:
                ck_bad += 1
            ck_info[str(step)] = {"file_sha256": C.sha_file(p), "weight_sha256": wsh,
                                  "bytes": p.stat().st_size,
                                  "new_connect_delta_l2_from_init": round(delta, 6),
                                  "fc_new_cols_max_abs": round(new_fc_norm, 8)}
        if ck_bad:
            problems.append({"run": rid, "issue": "ckpt_audit", "bad": ck_bad})
            entry["ok"] = False
        # summary checks
        sum_ok = (summ.get("steps") == 400 and summ.get("init_sha256") == C.X1_SHA and
                  summ.get("wide_init_weight_sha256") == init_sha and
                  summ.get("heldout_pcm_leak") == 0 and summ.get("dev98_pcm_leak") == 0 and
                  summ.get("same_stream_032C", {}).get("same_as_032C") is True and
                  summ.get("model_cfg", {}).get("params") == 161021 and
                  summ.get("three_way_asserts", {}).get("mismatches") == 0 and
                  summ.get("three_way_asserts", {}).get("len_checks", 0) > 0 and
                  summ.get("three_way_asserts", {}).get("ctc_length_checks", 0) > 0 and
                  float(summ.get("at_steps", {}).get("400", {}).get("grad_norm_new_connect_l2", 0)) > 0)
        if not sum_ok:
            problems.append({"run": rid, "issue": "summary_meta"})
            entry["ok"] = False
        entry.update({"wall_s": summ.get("wall_s"), "setup_wall_s": summ.get("setup_wall_s"),
                      "frames_total": summ.get("frames_total"), "loss_first": summ.get("loss_first"),
                      "loss_last": summ.get("loss_last"),
                      "at_steps": summ.get("at_steps"),
                      "letter_training_batch_all_steps": summ.get("letter_training_batch_all_steps"),
                      "three_way_asserts": summ.get("three_way_asserts"),
                      "peak_working_set_mb": summ.get("peak_working_set_mb"),
                      "ckpts": ck_info, "step_audit": {
                          "stream_mis": stream_mis, "frame_mis": frame_mis, "pw_mis": pw_mis,
                          "kind_mis": kind_mis, "order_mis": order_mis, "three_mis": three_mis,
                          "letter_mis": letter_frames_mis, "grad_missing": grad_missing,
                          "sha_chain_bad": sha_chain_bad}})
        runs[rid] = entry
    if all((HERE / f"TRAIN33_W_{sp}_1401.json").exists() for sp in FOLDS):
        t02 = (HERE / "TRAIN33_W_S02_1401.json").stat().st_mtime
        t04 = (HERE / "TRAIN33_W_S04_1401.json").stat().st_mtime
        if t04 < t02:
            problems.append({"issue": "S04_finished_before_S02"})
    out = {"task": "033 ZCode-A", "kind": "audit33_runs", "folds": list(FOLDS),
           "steps": list(STEPS), "x1_sha256": C.X1_SHA,
           "wide_init_weight_sha256": init_sha, "wide_init_meta": init_meta,
           "embed_alignment_all_ok": embed.get("all_ok"),
           "runs": runs, "problems": problems, "all_ok": not problems}
    (HERE / "AUDIT33_RUNS.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                             encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "n_problems": len(problems),
                      "runs_ok": {k: v["ok"] for k, v in runs.items()},
                      "problems": problems[:5]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
