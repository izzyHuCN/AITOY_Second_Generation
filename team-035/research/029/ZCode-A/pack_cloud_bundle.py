"""029 ZCode-A · validate/stage the cloud-exportable public pool bundle.

Default is dry-run validation. Actual archive creation requires --out and only
includes allowlisted CC BY 4.0 rows from PORTABLE_PUBLIC_POOL_029.csv. Refuses
on any path/license/private-token violation. Never touches user/S01-S05 audio,
private features, private-derived weights, or evaluation material.
"""
import argparse
import csv
import hashlib
import json
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
POOL = HERE / "PORTABLE_PUBLIC_POOL_029.csv"
ALLOWED = ("012-output/Harness-A/audio/wav16/pkg/", "harness-real-004/training/audio/wav16/")
BAD = ("target_real", "harness-desktop", "Harness-D", "018_录音预审", "harness-fresh-011",
       "zcode-synth", "S05", "private", "/user", "Users\\")


def sha_file(p):
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def validate(rows, verify_sha=False):
    errs = []
    for i, r in enumerate(rows):
        rel = r["audio_relpath"]
        if rel.startswith("/") or ":" in rel or "\\" in rel or ".." in rel.split("/"):
            errs.append({"row": i, "issue": "non_relative", "path": rel})
        if not rel.startswith(ALLOWED):
            errs.append({"row": i, "issue": "outside_allowed", "path": rel})
        if any(t.lower() in rel.lower() for t in BAD):
            errs.append({"row": i, "issue": "private_token", "path": rel})
        if r["license_name"] != "CC BY 4.0" or r["cloud_permission"] != "proven_cc_by" or r["split"] != "train":
            errs.append({"row": i, "issue": "license_or_split", "id": r["sample_id"]})
        p = D / rel
        if not p.exists():
            errs.append({"row": i, "issue": "missing", "path": rel})
        elif verify_sha and sha_file(p) != r["file_sha256"]:
            errs.append({"row": i, "issue": "sha_mismatch", "path": rel})
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="tar.gz output path; omitted => dry-run")
    ap.add_argument("--report", default=None)
    ap.add_argument("--verify-sha", action="store_true", help="re-hash all audio files (slow)")
    args = ap.parse_args()
    with POOL.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    errs = validate(rows, verify_sha=args.verify_sha)
    total_bytes = sum(int(r["audio_bytes"]) for r in rows)
    report = {
        "task": "029 ZCode-A", "kind": "cloud_bundle_dry_run" if not args.out else "cloud_bundle_built",
        "pool_rows": len(rows), "audio_bytes": total_bytes,
        "policy": "only CC BY 4.0 / proven_cc_by / train rows; relative paths under allowed public roots",
        "excluded_by_design": ["user/target_real_008", "h_d_live_200", "S01-S05 private audio",
                               "private features", "private-derived checkpoints", "eval sets/S05"],
        "validation_errors": errs,
        "would_include_manifest": "PORTABLE_PUBLIC_POOL_029.csv",
        "would_include_attribution": "ATTRIBUTION_AND_LICENSE_029.md",
    }
    if errs:
        report["ok"] = False
    else:
        if args.out:
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            with tarfile.open(out, "w:gz") as tf:
                tf.add(POOL, arcname=POOL.name)
                att = HERE / "ATTRIBUTION_AND_LICENSE_029.md"
                if att.exists():
                    tf.add(att, arcname=att.name)
                for r in rows:
                    p = D / r["audio_relpath"]
                    tf.add(p, arcname=r["audio_relpath"])
            report["archive"] = {"path": str(out), "bytes": out.stat().st_size,
                                 "sha256": sha_file(out)}
        report["ok"] = True
    if args.report:
        Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("kind", "ok", "pool_rows", "audio_bytes", "validation_errors")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
