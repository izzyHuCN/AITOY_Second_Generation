"""030 ZCode-A · training-stream / leakage / reproduction / B-sampling / C-head audit."""
import argparse
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]


def jl(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return [json.loads(l) for l in f if l.strip()]


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def sha_file(p):
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def heldout_pcm(sp):
    out = set()
    p = D / "018_录音预审" / ("dev.csv" if sp == "S04" else "train_candidate.csv")
    for r in csvrows(p):
        if r["speaker"] == sp:
            out.add(r["pcm_sha256"])
    return out


def load_steps(run_id):
    return [r for r in jl(HERE / "logs" / f"{run_id}.jsonl") if r.get("event") == "step"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fold", default="S02")
    ap.add_argument("--seed", type=int, default=1401)
    ap.add_argument("--arms", default="A,B,C")
    ap.add_argument("--check-frozen-log", default=None)
    ap.add_argument("--out", default=str(HERE / "AUDIT30_SELECTION.json"))
    args = ap.parse_args()
    arms = args.arms.split(",")
    sp = args.fold
    vindex = {r["v_id"]: r for r in jl(D / "harness-desktop-005" / "corpus" / "v_index.jsonl")}
    local = {f"{r['V']}__{r['speaker'].replace('libritts_r-', '')}__{r['mode']}": r
             for r in jl(D / "016_总控验收" / "local_train.jsonl")}
    held = heldout_pcm(sp)
    problems = []
    streams = {}
    for arm in arms:
        rid = f"{arm}_{sp}_{args.seed}"
        st = load_steps(rid)
        streams[arm] = st
        if len(st) != 400:
            problems.append({"arm": arm, "issue": "steps", "n": len(st)})
            continue
        leak = sum(1 for r in st for x in r["ordered_samples"] if x["pcm_sha256"] in held)
        if leak:
            problems.append({"arm": arm, "issue": "heldout_leak", "n": leak})
        # check each row count/order/kinds
        kinds = Counter()
        for r in st:
            ks = [x["kind"] for x in r["ordered_samples"]]
            if len(ks) != 21 or ks[:9] != ["old"] * 9 or ks[9:15] != ["synth"] * 6 \
                    or ks[15:17] != ["pair"] * 2 or ks[17:21] != ["new"] * 4:
                problems.append({"arm": arm, "issue": "slot_shape", "step": r.get("step")})
                break
            kinds.update(ks)
        # checkpoint audit
        ckp = HERE / "runs" / f"{rid}_s400.pt"
        if not ckp.exists():
            problems.append({"arm": arm, "issue": "missing_export"})
            continue
        import torch
        ck = torch.load(str(ckp), map_location="cpu", weights_only=True)
        if ck.get("params") != 109629 or len(ck.get("model", {})) != 14:
            problems.append({"arm": arm, "issue": "export_params", "params": ck.get("params")})
        if "intent_head" in ck or any("head" in k for k in ck.get("model", {})):
            problems.append({"arm": arm, "issue": "head_not_removed"})
        if ck.get("init_sha256") != "b5c0d286f520a5b5db2a4144cf6383e3cbb4e09fc1beb293f2d07fe22822fb82":
            problems.append({"arm": arm, "issue": "init_sha"})
        if ck.get("pipeline_hash") != "06ba6c1b4ce7c054":
            problems.append({"arm": arm, "issue": "pipeline"})
        if ck.get("weight_sha256") != st[-1]["weight_sha256"]:
            problems.append({"arm": arm, "issue": "final_weight_sha"})
    # A reproduction vs frozen log
    reps = {}
    if args.check_frozen_log and "A" in streams:
        fr = [r for r in jl(args.check_frozen_log) if r.get("event") == "step"]
        mism = []
        if len(fr) != 400:
            problems.append({"issue": "frozen_log_len", "n": len(fr)})
        for i in range(min(400, len(fr))):
            a = streams["A"][i]
            b = fr[i]
            if a["weight_sha256"] != b["weight_sha256"] or a["loss"] != b["loss"] \
                    or a["frames_by_source"] != b["frames_by_source"]:
                mism.append({"step": i + 1, "ours": [a["weight_sha256"], a["loss"]],
                             "frozen": [b["weight_sha256"], b["loss"]]})
            aid = [(x["kind"], x["id"], x["pcm_sha256"]) for x in a["ordered_samples"]]
            bid = [(x["kind"], x["id"], x["pcm_sha256"]) for x in b["ordered_samples"]]
            if aid != bid:
                mism.append({"step": i + 1, "issue": "ordered_samples"})
        reps["A_vs_frozen_steps_mismatch"] = len(mism)
        reps["A_first_mismatch"] = mism[:3]
        if mism:
            problems.append({"issue": "A_repro_mismatch", "n": len(mism)})
    # B / C stream audits
    if "B" in streams:
        sb = streams["B"]
        draws = [x for r in sb for x in r["ordered_samples"][9:15]]
        smeta = [x["sampling_meta"] for x in draws if "sampling_meta" in x]
        vc = Counter(x["intent"] for x in smeta)
        voices = Counter(x["voice"] for x in smeta)
        modes = Counter(x["mode"] for x in smeta)
        # local membership and text match
        bad_member = [x["id"] for x in draws if x["id"] not in local]
        bad_text = [x["id"] for x in draws if x["id"] not in local or local[x["id"]]["text"] != x["text"]]
        # distinct voices per (V) consistency: voice must be in distinct speaker list of local V
        byv = defaultdict(set)
        for vid, r in local.items():
            byv[vid.split("__")[0]].add(r["speaker"].replace("libritts_r-", ""))
        bad_voice = [x["id"] for x in draws if x.get("sampling_meta", {}).get("voice")
                     not in byv.get(x["sampling_meta"].get("V"), set())]
        reps["B"] = {
            "draws": len(draws), "with_meta": len(smeta),
            "intent_count_min": min(vc.values()) if vc else None,
            "intent_count_max": max(vc.values()) if vc else None,
            "intents": len(vc), "voices": dict(sorted(voices.items())),
            "modes": dict(sorted(modes.items())),
            "unique_V": len({x["V"] for x in smeta}),
            "bad_member": len(bad_member), "bad_text": len(bad_text), "bad_voice": len(bad_voice),
            "modes_not_voices_note": "voice chosen among distinct speakers of V; mode selected separately",
            "negative_slots_in_original_recipe": 0,
        }
        if len(draws) != 2400 or len(smeta) != 2400 or len(vc) != 61 or min(vc.values()) < 39 \
                or max(vc.values()) > 40 or bad_member or bad_text or bad_voice:
            problems.append({"arm": "B", "issue": "sampling_audit", "summary": reps["B"]})
        if "A" in streams:
            # non-synth slots identical to A; pair/old/new same real counts
            common_bad = 0
            for sa, sb2 in zip(streams["A"], sb):
                for i in range(21):
                    if i in range(9, 15):
                        continue
                    xa = sa["ordered_samples"][i]
                    xb = sb2["ordered_samples"][i]
                    if (xa["kind"], xa["id"], xa["pcm_sha256"]) != (xb["kind"], xb["id"], xb["pcm_sha256"]):
                        common_bad += 1
            reps["B"]["non_synth_slots_changed_vs_A"] = common_bad
            if common_bad:
                problems.append({"arm": "B", "issue": "non_synth_changed", "n": common_bad})
    if "C" in streams:
        sc = streams["C"]
        if "B" in streams:
            same_stream = all([(x["kind"], x["id"], x["pcm_sha256"]) for x in a["ordered_samples"]] ==
                              [(x["kind"], x["id"], x["pcm_sha256"]) for x in b["ordered_samples"]]
                              for a, b in zip(streams["B"], sc))
            reps["C_stream_matches_B"] = same_stream
            if not same_stream:
                problems.append({"arm": "C", "issue": "stream_differs_B"})
        checks = [r.get("intent_aux", {}) for r in sc if r.get("intent_aux", {}).get("ce_grad_norm_all")]
        req_steps = {1, 2, 20, 200, 400}
        got_steps = {r["step"] for r in sc if "ce_grad_norm_all" in r.get("intent_aux", {})}
        aux_ok = (len(checks) >= 5 and got_steps >= req_steps
                  and all(x["ce_grad_norm_all"] > 0 and x["head_weight_grad_norm_from_ce"] > 0
                          for x in checks)
                  and all(x.get("head_weight_delta_after_step", 0) > 0 for x in checks))
        reps["C"] = {"aux_check_steps": sorted(got_steps), "aux_checks": len(checks),
                     "aux_grad_ok": aux_ok,
                     "first_aux": checks[0] if checks else None,
                     "ce_loss_first": sc[0]["intent_aux"].get("ce_total") if sc else None,
                     "export_files": sorted(p.name for p in (HERE / "runs").glob(f"C_{sp}_{args.seed}_s*.pt"))}
        if not aux_ok:
            problems.append({"arm": "C", "issue": "aux_grad_check", "steps": sorted(got_steps)})
    # X1 init training batch overlap with held-out speaker recordings
    batch = jl(D / "zcode-training-010" / "BATCH_009_V2.jsonl")
    batch_pcm = {r.get("sha256") for r in batch}
    x1_overlap = sorted(batch_pcm & held)
    reps["x1_init_batch_vs_heldout_pcm_overlap"] = len(x1_overlap)
    if x1_overlap:
        problems.append({"issue": "x1_init_overlaps_heldout", "n": len(x1_overlap)})
    out = {"task": "030 ZCode-A", "kind": "audit30", "fold": f"{sp}_{args.seed}",
           "arms": arms, "heldout_pcm_count": len(held), "reproduction": reps,
           "problems": problems, "all_ok": not problems}
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "problems": problems[:5],
                      "A_vs_frozen": reps.get("A_vs_frozen_steps_mismatch"),
                      "B_sampling": {k: reps.get("B", {}).get(k) for k in
                                     ("draws", "intent_count_min", "intent_count_max", "unique_V",
                                      "modes", "non_synth_slots_changed_vs_A")},
                      "C_aux_ok": reps.get("C", {}).get("aux_grad_ok")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
