"""029 ZCode-A · verify portable public pool exclusions and coverage tables."""
import csv
import hashlib
import json
from collections import Counter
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


def main():
    problems = []
    pool = csvrows(HERE / "PORTABLE_PUBLIC_POOL_029.csv")
    allowed = ("012-output/Harness-A/audio/wav16/pkg/", "harness-real-004/training/audio/wav16/")
    bad_tokens = ("target_real", "harness-desktop", "Harness-D", "018_录音预审", "harness-fresh-011",
                  "zcode-synth", "S05", "private", "/user", "Users\\")
    root_counts = Counter()
    for i, r in enumerate(pool):
        rel = r["audio_relpath"]
        if rel.startswith("/") or ":" in rel or "\\" in rel or ".." in rel.split("/"):
            problems.append({"row": i, "issue": "non_portable_path", "path": rel})
        if not rel.startswith(allowed):
            problems.append({"row": i, "issue": "path_outside_allowed", "path": rel})
        if any(t.lower() in rel.lower() for t in bad_tokens):
            problems.append({"row": i, "issue": "private_token_in_path", "path": rel})
        root_counts[allowed[0] if rel.startswith(allowed[0]) else allowed[1]] += 1
        if r["license_name"] != "CC BY 4.0" or r["cloud_permission"] != "proven_cc_by" or r["split"] != "train":
            problems.append({"row": i, "issue": "license_or_split", "r": r["sample_id"]})
        if not (D / rel).exists():
            problems.append({"row": i, "issue": "missing_file", "path": rel})
    if len(pool) != 17417:
        problems.append({"issue": "pool_count", "n": len(pool)})
    if len({r["sample_id"] for r in pool}) != 17417 or len({r["file_sha256"] for r in pool}) != 17417 \
            or len({r["pcm_sha256"] for r in pool}) != 17417:
        problems.append({"issue": "pool_duplicates"})
    # private manifest hash overlap checks (no audio opened; S05 never read)
    priv_file = set()
    priv_pcm = set()
    for r in jl(D / "zcode-training-010" / "BATCH_009_V2.jsonl"):
        for k in ("sha256", "pcm_sha256"):
            if r.get(k):
                (priv_file if k == "sha256" else priv_pcm).add(r[k])
    for r in jl(D / "012-output" / "Harness-D" / "live-20261212" / "TRAIN_PACKAGE_200" / "usable.jsonl"):
        for k in ("wav_sha256", "original_sha256", "pcm_sha256"):
            if r.get(k):
                (priv_file if k != "pcm_sha256" else priv_pcm).add(r[k])
    for r in jl(D / "harness-fresh-011" / "FRESH_READY.jsonl"):
        if r.get("pcm_sha256"):
            priv_pcm.add(r["pcm_sha256"])
    for p in (D / "018_录音预审" / "train_candidate.csv", D / "018_录音预审" / "dev.csv"):
        for r in csvrows(p):
            priv_file.add(r["sha256"])
            priv_pcm.add(r["pcm_sha256"])
    pub_file = {r["file_sha256"] for r in pool}
    pub_pcm = {r["pcm_sha256"] for r in pool}
    overlap_file = sorted(pub_file & priv_file)
    overlap_pcm = sorted(pub_pcm & priv_pcm)
    if overlap_file or overlap_pcm:
        problems.append({"issue": "private_overlap", "file": overlap_file[:5], "pcm": overlap_pcm[:5]})
    # coverage table checks
    cov = csvrows(HERE / "TARGET_SENTENCE_VOICE_COVERAGE_029.csv")
    cok = len(cov) == 1000 and len({r["V"] for r in cov}) == 1000
    dist = Counter(int(r["local_clean_voice_count"]) for r in cov)
    missing = sorted(r["V"] for r in cov if int(r["local_clean_voice_count"]) == 0)
    single = sorted(r["V"] for r in cov if int(r["local_clean_voice_count"]) == 1)
    if not cok:
        problems.append({"issue": "coverage_table"})
    if any(int(r["cloud_ready_synthetic_voice_count"]) != 0 for r in cov):
        problems.append({"issue": "cloud_ready_should_be_zero_pending"})
    pair = csvrows(HERE / "CONFUSABLE_PAIR_SAMPLING_029.csv")
    if len(pair) != 20:
        problems.append({"issue": "pair_count", "n": len(pair)})
    front = json.loads((HERE / "FRONTEND_VERSION_029.json").read_text(encoding="utf-8"))
    if front["version"] != "007-pipeline-v2-trimonly" or front["param_hash"] != "06ba6c1b4ce7c054":
        problems.append({"issue": "frontend_version"})
    out = {
        "task": "029 ZCode-A", "kind": "verify_pool29",
        "public_pool_rows": len(pool), "allowed_root_counts": dict(root_counts),
        "license_counts": dict(Counter(r["license_name"] for r in pool)),
        "cloud_permission_counts": dict(Counter(r["cloud_permission"] for r in pool)),
        "split_counts": dict(Counter(r["split"] for r in pool)),
        "private_hashes_checked": {"file": len(priv_file), "pcm": len(priv_pcm),
                                   "s05_read": False, "note": "manifests only; S05 not read"},
        "private_overlap": {"file": overlap_file, "pcm": overlap_pcm},
        "coverage": {"rows": len(cov), "voice_count_dist": {str(k): v for k, v in sorted(dist.items())},
                     "missing_count": len(missing), "missing_ids": missing,
                     "single_voice_count": len(single), "single_voice_ids": single},
        "confusable_pairs": len(pair),
        "frontend": {"version": front["version"], "param_hash": front["param_hash"]},
        "problems": problems, "all_ok": not problems,
    }
    (HERE / "VERIFY_POOL_029.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                               encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "problems": problems[:3],
                      "rows": len(pool), "roots": dict(root_counts),
                      "overlap": {"file": len(overlap_file), "pcm": len(overlap_pcm)},
                      "missing": missing, "single": len(single)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
