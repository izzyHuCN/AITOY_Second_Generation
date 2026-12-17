"""031 ZCode-A · verify pair2/P/K/old/new labels, hashes, speaker isolation, near-duplicates."""
import csv
import hashlib
import io
import json
import wave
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


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def pcm_of(p):
    with wave.open(str(p), "rb") as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 16000), str(p)
        return w.readframes(w.getnframes())


def main():
    vindex = {r["v_id"]: r for r in jl(D / "harness-desktop-005" / "corpus" / "v_index.jsonl")}
    problems = []
    # 1 pairs_final real P and synth K labels/hashes
    pairs = jl(D / "018" / "ZCode-A" / "pairs_final_018.jsonl")
    local_rows = jl(D / "016_总控验收" / "local_train.jsonl")
    local_by_id = {f"{x['V']}__{x['speaker'].replace('libritts_r-', '')}__{x['mode']}": x for x in local_rows}
    p_speakers = Counter()
    pair_pcm = set()
    pair_rows = []
    for r in pairs:
        p_speakers[r["speaker"]] += 1
        if r["text"] != vindex[r["V"]]["text"]:
            problems.append({"issue": "P_text_mismatch", "V": r["V"]})
        if r["speaker"] == "S04":
            problems.append({"issue": "P_S04_present", "V": r["V"]})
        wav = D / "018" / "ZCode-A" / "data" / "real_wav2_1401" / f"{r['V']}_{r['speaker']}.wav"
        if not wav.exists():
            problems.append({"issue": "P_missing_file", "V": r["V"]})
            continue
        raw = wav.read_bytes()
        if sha_bytes(raw) != r["real_file_sha256"]:
            problems.append({"issue": "P_file_sha_mismatch", "V": r["V"]})
        pcm = pcm_of(wav)
        if sha_bytes(pcm) != r["real_pcm_sha256"]:
            problems.append({"issue": "P_pcm_sha_mismatch", "V": r["V"]})
        if r["real_pcm_sha256"] in pair_pcm:
            problems.append({"issue": "P_duplicate_pcm", "V": r["V"]})
        pair_pcm.add(r["real_pcm_sha256"])
        # synth side
        swav = Path(r["synth_path"])
        if not swav.exists():
            problems.append({"issue": "K_missing_file", "V": r["V"]})
        else:
            sraw = swav.read_bytes()
            if sha_bytes(sraw) != r["synth_file_sha256"]:
                problems.append({"issue": "K_file_sha_mismatch", "V": r["V"]})
            spcm = pcm_of(swav)
            if sha_bytes(spcm) != r["synth_pcm_sha256"]:
                problems.append({"issue": "K_pcm_sha_mismatch", "V": r["V"]})
        lr = local_by_id.get(r["synth_id"])
        if not lr or lr["text"] != vindex[r["V"]]["text"]:
            problems.append({"issue": "K_local_text", "V": r["V"], "id": r["synth_id"]})
        pair_rows.append({"V": r["V"], "speaker": r["speaker"], "text": r["text"],
                          "P_pcm": r["real_pcm_sha256"], "K_id": r["synth_id"]})
    # 2 fold tables P/K use consistency for seed 1401 four folds
    fold_info = {}
    for sp in ("S01", "S02", "S03", "S04"):
        fold = csvrows(D / "021_总控验收" / f"{sp}_1401.csv")
        use = Counter(r["use"] for r in fold)
        bad_use = 0
        pair_by_v = {r["V"]: r for r in pairs}
        for r in fold:
            V = r["V"]
            p = pair_by_v.get(V)
            if not p:
                bad_use += 1; continue
            should = "K" if p["speaker"] == sp else "P"
            if r["use"] != should:
                bad_use += 1
            if r["use"] == "P" and p["speaker"] == sp:
                bad_use += 1
            if r["pcm_sha256"] != (p["real_pcm_sha256"] if r["use"] == "P" else
                                   next(x["synth_pcm_sha256"] for x in pairs if x["V"] == V)):
                bad_use += 1
        fold_info[sp] = {"rows": len(fold), "uses": dict(use), "bad_use_or_pcm": bad_use}
        if bad_use:
            problems.append({"issue": "fold_use", "speaker": sp, "bad": bad_use})
    # 3 old/new labels + hash + dev98 isolation
    batch = jl(D / "zcode-training-010" / "BATCH_009_V2.jsonl")
    dev98 = [r for r in batch if r.get("role") == "dev"]
    old = [r for r in batch if r.get("role") == "adapt"]
    new = jl(D / "012-output" / "Harness-D" / "live-20261212" / "TRAIN_PACKAGE_200" / "usable.jsonl")
    old_bad = new_bad = 0
    old_pcm = set(); new_pcm = set(); dev_pcm = set()
    for r in old:
        if r["text"] != vindex[r["item_id"]]["text"]:
            old_bad += 1
        wav = Path(r["wav"])
        if not wav.exists() or sha_bytes(pcm_of(wav)) != r["sha256"]:
            old_bad += 1
        old_pcm.add(r["sha256"])
    for r in new:
        if r["text"] != vindex[r["v_id"]]["text"]:
            new_bad += 1
        wav = Path(r["audio_path"])
        if not wav.exists() or sha_bytes(pcm_of(wav)) != r["pcm_sha256"]:
            new_bad += 1
        new_pcm.add(r["pcm_sha256"])
    for r in dev98:
        dev_pcm.add(r["sha256"])
    if old_bad or new_bad:
        problems.append({"issue": "old_new_labels_hashes", "old_bad": old_bad, "new_bad": new_bad})
    overlap_dev = {"user_old": len(dev_pcm & old_pcm), "user_new": len(dev_pcm & new_pcm),
                   "pair_real": len(dev_pcm & pair_pcm)}
    if any(overlap_dev.values()):
        problems.append({"issue": "dev98_pcm_overlap", "overlap": overlap_dev})
    # 4 pilot135 audit
    pilot = csvrows(D / "030_总控验收" / "pilot135.csv")
    pbad = 0
    for r in pilot:
        if r.get("training_eligible") != "1" or r.get("qc_status") != "pass":
            pbad += 1
        if r["transcript"] != vindex[r["target_id"]]["text"]:
            pbad += 1
        p = D / r["audio_path"]
        if not p.exists() or sha_bytes(p.read_bytes()) != r["sha256"] or sha_bytes(pcm_of(p)) != r["pcm_sha256"]:
            pbad += 1
    if pbad:
        problems.append({"issue": "pilot135", "bad": pbad})
    out = {
        "task": "031 ZCode-A", "kind": "audit31_assets",
        "pair2": {"pairs": len(pairs), "speakers": dict(p_speakers), "unique_pcm": len(pair_pcm),
                  "labels_match_vindex": len(pairs) - len([p for p in problems if "P_text" in p["issue"]]),
                  "all_files_hash_pcm_checked": True},
        "fold_tables_1401": fold_info,
        "old_new": {"old_rows": len(old), "new_rows": len(new), "old_bad": old_bad, "new_bad": new_bad,
                    "old_unique_pcm": len(old_pcm), "new_unique_pcm": len(new_pcm),
                    "old_new_pcm_overlap": len(old_pcm & new_pcm),
                    "user_grouping": "old (BATCH_009_V2 adapt) + new (Harness-D live) grouped as USER speaker"},
        "dev98": {"rows": len(dev98), "unique_pcm": len(dev_pcm), "pcm_overlap_with_training_pools": overlap_dev},
        "pilot135": {"rows": len(pilot), "unique_V": len({r["target_id"] for r in pilot}),
                     "voices": dict(Counter(r["voice_id"] for r in pilot)), "bad": pbad,
                     "tree": r"030/Harness-B/audio"},
        "near_duplicate_notes": "exact file/PCM hash duplicates checked; same-V text across speakers is expected and not audio duplicate",
        "problems": problems, "all_ok": not problems,
    }
    (HERE / "AUDIT31_ASSETS.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "problems": problems[:5],
                      "pair_speakers": dict(p_speakers), "fold_tables": fold_info,
                      "old_new": out["old_new"], "dev98_overlap": overlap_dev,
                      "pilot": out["pilot135"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
