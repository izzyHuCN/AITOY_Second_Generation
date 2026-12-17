"""031 ZCode-A · scalable pure-public manifest (all Q intersection rows, license checked,
Q excluded 322 disjoint) + subset-size plan. No cloud/upload, no audio copied."""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main():
    inter = csvrows(D / "029_总控验收" / "public_intersection_local_review.csv")
    excl = csvrows(D / "029_总控验收" / "excluded.csv")
    if len(excl) != 322:
        raise SystemExit(f"Q excluded rows {len(excl)}")
    excl_ids = {x["sample_id"] for x in excl}
    ok = {x["sample_id"]: x["sha256"] for x in inter}
    pool = csvrows(D / "029" / "ZCode-A" / "PORTABLE_PUBLIC_POOL_029.csv")
    rows = []
    bad = []
    for x in pool:
        if x["sample_id"] not in ok:
            continue
        if x["sample_id"] in excl_ids:
            bad.append({"sample_id": x["sample_id"], "issue": "excluded_322"})
            continue
        if ok[x["sample_id"]] != x["file_sha256"]:
            bad.append({"sample_id": x["sample_id"], "issue": "intersection_sha_mismatch"})
            continue
        if x["license_name"] != "CC BY 4.0" or x["cloud_permission"] != "proven_cc_by" or x["split"] != "train":
            bad.append({"sample_id": x["sample_id"], "issue": "license_or_split"})
            continue
        p = D / x["audio_relpath"]
        if not p.exists():
            bad.append({"sample_id": x["sample_id"], "issue": "missing_file"})
            continue
        rows.append({
            "sample_id": x["sample_id"], "text": x["text"], "audio_relpath": x["audio_relpath"],
            "file_sha256": x["file_sha256"], "pcm_sha256": x["pcm_sha256"],
            "license_name": x["license_name"], "license_url": x["license_url"],
            "license_evidence": x["license_evidence"], "source": x["source"],
            "source_id": x["source_id"], "source_url": x["source_url"],
            "speaker": x["speaker"], "duration_s": x["duration_s"], "usage": x["usage"],
            "audio_bytes": x["audio_bytes"], "cloud_permission": x["cloud_permission"],
            "frontend_version": x["frontend_version"], "frontend_param_hash": x["frontend_param_hash"],
        })
    if bad:
        raise SystemExit(f"public scale manifest problems: {bad[:5]}")
    with (HERE / "PUBLIC_MANIFEST_EXT_031.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    rows_sorted = sorted(rows, key=lambda r: r["file_sha256"])
    total_bytes = sum(int(r["audio_bytes"]) for r in rows)
    sizes = []
    for n in (128, 512, 2048, len(rows)):
        sub = rows_sorted[:n]
        sizes.append({"subset_rows": len(sub), "audio_bytes": sum(int(r["audio_bytes"]) for r in sub),
                      "tar_est_bytes": round(sum(int(r["audio_bytes"]) for r in sub) * 0.80),
                      "unique_speakers": len({r["speaker"] for r in sub}),
                      "usage_counts": dict(Counter(r["usage"] for r in sub))})
    out = {
        "task": "031 ZCode-A", "kind": "public_scale_manifest",
        "intersection_rows": len(inter), "q_excluded_322_rows": len(excl),
        "manifest_rows": len(rows), "excluded_in_manifest": 0,
        "unique_speakers": len({r["speaker"] for r in rows}),
        "audio_bytes": total_bytes,
        "license_counts": dict(Counter(r["license_name"] for r in rows)),
        "source_counts": dict(Counter(r["source_id"] for r in rows)),
        "usage_counts": dict(Counter(r["usage"] for r in rows)),
        "subset_plan_rows_derived_from_manifest": sizes,
        "note": "manifest is scalable (no fixed 17417/128 constant in selection logic); includes only "
                "Q intersection rows with verified CC BY 4.0/proven_cc_by train status; no audio copied here; "
                "random-init standalone smoke trainer remains 030/ZCode-A/PURE_PUBLIC_PACKAGE_030.tar.gz",
        "input_hashes": {
            "029_总控验收/public_intersection_local_review.csv": hashlib.sha256(
                (D / "029_总控验收" / "public_intersection_local_review.csv").read_bytes()).hexdigest(),
            "029_总控验收/excluded.csv": hashlib.sha256(
                (D / "029_总控验收" / "excluded.csv").read_bytes()).hexdigest(),
            "029/ZCode-A/PORTABLE_PUBLIC_POOL_029.csv": hashlib.sha256(
                (D / "029" / "ZCode-A" / "PORTABLE_PUBLIC_POOL_029.csv").read_bytes()).hexdigest(),
        },
    }
    (HERE / "PUBLIC_SCALE_031.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("manifest_rows", "unique_speakers", "audio_bytes",
                                          "license_counts", "subset_plan_rows_derived_from_manifest")},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
