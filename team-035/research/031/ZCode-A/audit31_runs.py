"""031 ZCode-A · audit main BAL and ablation P135 training logs."""
import csv
import hashlib
import json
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


def heldout_pcm(sp):
    out = set()
    for r in csvrows(D / "018_录音预审" / ("dev.csv" if sp == "S04" else "train_candidate.csv")):
        if r["speaker"] == sp:
            out.add(r["pcm_sha256"])
    return out


def dev98_pcm():
    return {r["sha256"] for r in jl(D / "zcode-training-010" / "BATCH_009_V2.jsonl")
            if r.get("role") == "dev"}


def main():
    problems = []
    out = {"task": "031 ZCode-A", "kind": "audit31_runs", "main": {}, "ablation": {}}
    devpcm = dev98_pcm()
    frozen_common = {}
    for sp in ("S01", "S02", "S03"):
        st = [r for r in jl(D / "022" / "ZCode-A" / "logs" / f"{sp}_1401.jsonl") if r.get("event") == "step"]
        frozen_common[sp] = st
    # S04_1401 baseline P log
    p1401 = [r for r in jl(D / "020" / "Codex" / "cached" / "redo" / "p1401.jsonl") if r.get("event") == "step"]
    for sp in ("S01", "S02", "S03", "S04"):
        rid = f"BAL_{sp}_1401"
        lp = HERE / "logs" / f"{rid}.jsonl"
        spath = HERE / f"TRAIN31_{rid}.json"
        if not lp.exists() or not spath.exists():
            out["main"][sp] = {"present": False}
            continue
        start = jl(lp)[0]
        st = [r for r in jl(lp) if r.get("event") == "step"]
        s = json.loads(spath.read_text(encoding="utf-8"))
        held = heldout_pcm(sp)
        bad_shape = bad_leak = bad_dev = bad_pair = 0
        common_changed = 0
        sp_counts = Counter()
        rec_ids = defaultdict(set)
        synth_speakers = set()
        for i, r in enumerate(st):
            ks = [x["kind"] for x in r["ordered_samples"]]
            if ks != ["old"] * 9 + ["synth"] * 6 + ["pair"] * 2 + ["new"] * 4:
                bad_shape += 1
            for x in r["ordered_samples"]:
                if x["pcm_sha256"] in held:
                    bad_leak += 1
                if x["pcm_sha256"] in devpcm:
                    bad_dev += 1
                if x["kind"] in ("old", "new"):
                    spk = x.get("speaker")
                    if not spk or spk == sp:
                        bad_pair += 1
                    else:
                        sp_counts[spk] += 1
                        rec_ids[spk].add(x["id"])
                if x["kind"] == "synth":
                    synth_speakers.add(x.get("speaker", ""))
            # pair weight formula
            num = r["pair_weight_num"]; den = r["pair_weight_den"]
            if num != min(r["frames_k_pair"], r["frames_mixed_pair"]) or den != r["frames_mixed_pair"] \
                    or abs(r["pair_weight"] - num / den) > 1e-7:
                bad_pair += 1
            # synth6+pair2 unchanged vs frozen log where available
            if sp != "S04":
                fr = frozen_common[sp][i]["ordered_samples"]
                for slot in list(range(9, 17)):
                    if (r["ordered_samples"][slot]["id"], r["ordered_samples"][slot]["pcm_sha256"]) != \
                       (fr[slot]["id"], fr[slot]["pcm_sha256"]):
                        common_changed += 1
            else:
                fr = p1401[i]["ordered_samples"]
                for slot in range(9, 15):
                    if (r["ordered_samples"][slot]["id"], r["ordered_samples"][slot]["pcm_sha256"]) != \
                       (fr[slot]["id"], fr[slot]["pcm_sha256"]):
                        common_changed += 1
        # export
        exp = HERE / "runs" / f"{rid}_s400.pt"
        ck_ok = False
        if exp.exists():
            import torch
            ck = torch.load(str(exp), map_location="cpu", weights_only=True)
            x1_sha = hashlib.sha256((D / "zcode-training-010" / "runs" / "ctc9_X1.pt").read_bytes()).hexdigest()
            ck_ok = (ck.get("params") == 109629 and ck.get("init_sha256") == x1_sha
                     and ck.get("weight_sha256") == st[-1]["weight_sha256"])
        rep = {k: round(v / len(rec_ids[k]), 3) for k, v in sorted(sp_counts.items())}
        rec = {"present": True, "steps": len(st), "init_sha": start.get("init_sha256"),
               "weights_ok": ck_ok, "bad_shape": bad_shape, "heldout_pcm_leak": bad_leak,
               "dev98_pcm_leak": bad_dev, "bad_pair_or_speaker": bad_pair,
               "non_old_new_slots_changed_vs_frozen": common_changed,
               "speaker_draws": dict(sorted(sp_counts.items())),
               "speaker_unique_recordings": {k: len(v) for k, v in sorted(rec_ids.items())},
               "speaker_repeat_rate": rep,
               "speaker_draws_balanced_max_minus_min": (max(sp_counts.values()) - min(sp_counts.values()))
               if sp_counts else None,
               "synth_voice_speakers": sorted(synth_speakers),
               "export_bytes": exp.stat().st_size if exp.exists() else None,
               "weight_sha256": st[-1]["weight_sha256"] if st else None,
               "loss_first": s.get("loss_first"), "loss_last": s.get("loss_last"),
               "wall_s": s.get("wall_s")}
        out["main"][sp] = rec
        if (len(st) != 400 or bad_shape or bad_leak or bad_dev or bad_pair or common_changed
                or not ck_ok or rec["speaker_draws_balanced_max_minus_min"] not in (0, 1)):
            problems.append({"fold": rid, "issue": "main_audit", "detail": rec})
    # P135 ablation
    rid = "P135_S02_1401"
    lp = HERE / "logs" / f"{rid}.jsonl"
    if lp.exists() and (HERE / f"TRAIN31_{rid}.json").exists():
        st = [r for r in jl(lp) if r.get("event") == "step"]
        s = json.loads((HERE / f"TRAIN31_{rid}.json").read_text(encoding="utf-8"))
        bad = 0; p135_slots = 0; p135_ids = set(); held_leak = 0
        held = heldout_pcm("S02")
        for r in st:
            ks = [x["kind"] for x in r["ordered_samples"]]
            if ks != ["old"] * 9 + ["synth"] * 6 + ["pair"] * 2 + ["new"] * 4:
                bad += 1
            x = r["ordered_samples"][9]
            if "p135_meta" not in x:
                bad += 1
            else:
                p135_slots += 1; p135_ids.add(x["id"])
            for z in r["ordered_samples"]:
                if z["pcm_sha256"] in held:
                    held_leak += 1
        exp = HERE / "runs" / f"{rid}_s400.pt"
        out["ablation"]["P135_S02_1401"] = {
            "present": True, "steps": len(st), "bad_shape_or_meta": bad, "heldout_pcm_leak": held_leak,
            "p135_slots_drawn": p135_slots, "p135_unique_used": len(p135_ids),
            "sampling": s.get("sampling"), "weight_sha256": st[-1]["weight_sha256"] if st else None,
            "export_bytes": exp.stat().st_size if exp.exists() else None,
            "loss_first": s.get("loss_first"), "loss_last": s.get("loss_last"), "wall_s": s.get("wall_s")}
        if bad or held_leak or p135_slots != 400:
            problems.append({"issue": "ablation_audit", "detail": out["ablation"]["P135_S02_1401"]})
    out["problems"] = problems
    out["all_ok"] = not problems
    (HERE / "AUDIT31_RUNS.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "problems": problems[:3],
                      "main": {k: {"steps": v.get("steps"), "draws": v.get("speaker_draws"),
                                   "repeat": v.get("speaker_repeat_rate"),
                                   "leak": v.get("heldout_pcm_leak"),
                                   "common_changed": v.get("non_old_new_slots_changed_vs_frozen")}
                               for k, v in out["main"].items()},
                      "ablation": out["ablation"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
