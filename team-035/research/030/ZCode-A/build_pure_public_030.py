"""Build a standalone pure-public package (128 CC BY 4.0 rows from Q intersection).

Only reads Q intersection review list + Q excluded list + 029 portable public pool
metadata and public audio; refuses to include any of the 322 excluded rows.
Writes staging dir + tar.gz under 030/ZCode-A only.
"""
import csv
import hashlib
import io
import json
import shutil
import tarfile
import time
import wave
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
Q = D / "029_总控验收"
R29 = D / "029" / "ZCode-A"
TEMPLATE = HERE / "package_template"
STAGE = HERE / "pure_public_package"


def sha_file(p):
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main():
    inter = csvrows(Q / "public_intersection_local_review.csv")
    excl = csvrows(Q / "excluded.csv")
    if len(excl) != 322:
        raise SystemExit(f"Q excluded rows {len(excl)} != 322")
    ok = {x["sample_id"]: x["sha256"] for x in inter}
    excluded_ids = {x["sample_id"] for x in excl}
    if set(ok) & excluded_ids:
        raise SystemExit("Q intersection and excluded overlap")
    pool = csvrows(R29 / "PORTABLE_PUBLIC_POOL_029.csv")
    cand = [x for x in pool if x["usage"] in ("a_phrase", "c_general_trial")
            and ok.get(x["sample_id"]) == x["file_sha256"]]
    cand.sort(key=lambda x: x["file_sha256"])
    rows = cand[:128]
    if len(rows) != 128:
        raise SystemExit(f"selected rows {len(rows)} != 128")
    if any(x["sample_id"] in excluded_ids for x in rows):
        raise SystemExit("excluded 322 row would enter package")
    for x in rows:
        if x["license_name"] != "CC BY 4.0" or x["cloud_permission"] != "proven_cc_by" or x["split"] != "train":
            raise SystemExit(f"license/split refused {x['sample_id']}")
        p = D / x["audio_relpath"]
        raw = p.read_bytes()
        if hashlib.sha256(raw).hexdigest() != x["file_sha256"]:
            raise SystemExit(f"file hash mismatch {x['sample_id']}")
        with wave.open(io.BytesIO(raw), "rb") as w:
            if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (1, 2, 16000):
                raise SystemExit(f"format mismatch {x['sample_id']}")
            pcm = w.readframes(w.getnframes())
        if hashlib.sha256(pcm).hexdigest() != x["pcm_sha256"]:
            raise SystemExit(f"pcm hash mismatch {x['sample_id']}")
    # staging
    if STAGE.exists():
        shutil.rmtree(STAGE)
    (STAGE / "data").mkdir(parents=True)
    for f in ("public_train.py", "frontend.py", "model_x1.py"):
        shutil.copy2(TEMPLATE / f, STAGE / f)
    shutil.copy2(D / "zcode-training-010" / "PIPELINE.json", STAGE / "pipeline.json")
    man = []
    total_bytes = 0
    for x in rows:
        src = D / x["audio_relpath"]
        dst_rel = f"data/{x['sample_id']}.wav"
        shutil.copy2(src, STAGE / dst_rel)
        total_bytes += src.stat().st_size
        man.append({
            "sample_id": x["sample_id"], "text": x["text"], "audio_relpath": dst_rel,
            "file_sha256": x["file_sha256"], "pcm_sha256": x["pcm_sha256"],
            "license_name": x["license_name"], "license_url": x["license_url"],
            "license_evidence": x["license_evidence"], "source": x["source"],
            "source_id": x["source_id"], "source_url": x["source_url"],
            "speaker": x["speaker"], "duration_s": x["duration_s"], "usage": x["usage"],
            "cloud_permission": x["cloud_permission"],
            "frontend_version": x["frontend_version"],
            "frontend_param_hash": x["frontend_param_hash"],
        })
    cols = list(man[0].keys())
    with (STAGE / "manifest.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(man)
    # license/attribution doc (derived from 029 attribution, specific to this 128-row subset)
    attr = (R29 / "ATTRIBUTION_AND_LICENSE_029.md").read_text(encoding="utf-8")
    (STAGE / "LICENSE_ATTRIBUTION.md").write_text(
        "# Pure-public smoke package subset (128 rows)\n\n"
        "This package contains 128 CC BY 4.0 public training rows from the Q 029 intersection "
        "of the portable public pool and the Harness-B eligible list; none of the 322 excluded rows is included. "
        "Audio is relative under data/; all manifests include license_name=CC BY 4.0 and cloud_permission=proven_cc_by.\n\n"
        + attr, encoding="utf-8")
    (STAGE / "README.md").write_text(
        "# pure_public_030 package\n\n"
        "Standalone random-init X1 smoke trainer. No dependency on any external workspace path, old checkpoint, "
        "fixed pool count, or private list.\n\n"
        "Run (from an empty extraction directory or the package dir):\n"
        "  python -I public_train.py --verify-only\n"
        "  python -I public_train.py --steps 8 --seed 20261215 --out run/cont.pt --log run/cont.jsonl\n"
        "  python -I public_train.py --steps 4 --seed 20261215 --out run/s4.pt --log run/split.jsonl\n"
        "  python -I public_train.py --resume run/s4.pt --steps 8 --seed 20261215 --out run/s8.pt --log run/split.jsonl\n\n"
        "Exit codes: 0 ok; 2 hash/license/verify refusal; 3 timeout; 4 old/incompatible checkpoint refused; "
        "5 checkpoint/manifest mismatch.\n", encoding="utf-8")
    pkg_info = {
        "package_marker": "pure_public_030_v1", "rows": len(rows),
        "license": "CC BY 4.0", "cloud_permission": "proven_cc_by",
        "manifest_sha256": sha_file(STAGE / "manifest.csv"),
        "q_excluded_322_checked_disjoint": True,
        "audio_bytes": total_bytes,
        "files": {f: sha_file(STAGE / f) for f in ("public_train.py", "frontend.py",
                                                   "model_x1.py", "pipeline.json")},
    }
    (STAGE / "PACKAGE_INFO.json").write_text(json.dumps(pkg_info, ensure_ascii=False, indent=2) + "\n",
                                             encoding="utf-8")
    tar_path = HERE / "PURE_PUBLIC_PACKAGE_030.tar.gz"
    with tarfile.open(tar_path, "w:gz") as tf:
        for p in sorted(STAGE.rglob("*")):
            if p.is_file():
                tf.add(p, arcname="pure_public_package/" + p.relative_to(STAGE).as_posix())
    summary = {
        "task": "030 ZCode-A", "kind": "pure_public_package",
        "package_marker": "pure_public_030_v1",
        "rows": len(rows), "unique_speakers": len({x["speaker"] for x in rows}),
        "by_usage": dict(Counter(x["usage"] for x in rows)),
        "by_source": dict(Counter(x["source"] for x in rows)),
        "audio_bytes": total_bytes,
        "licenses": dict(Counter(x["license_name"] for x in rows)),
        "cloud_permission": dict(Counter(x["cloud_permission"] for x in rows)),
        "q_intersection_rows": len(inter), "q_excluded_322_rows": len(excl),
        "excluded_in_package": 0,
        "selection": "usage in (a_phrase,c_general_trial), sample_id/sha in Q public_intersection_local_review.csv, "
                     "sorted by file_sha256, first 128; Q excluded.csv 322 rows checked disjoint",
        "tar": {"path": str(tar_path), "bytes": tar_path.stat().st_size, "sha256": sha_file(tar_path)},
        "staging_dir": str(STAGE),
        "input_hashes": {
            "Q/public_intersection_local_review.csv": sha_file(Q / "public_intersection_local_review.csv"),
            "Q/excluded.csv": sha_file(Q / "excluded.csv"),
            "029/ZCode-A/PORTABLE_PUBLIC_POOL_029.csv": sha_file(R29 / "PORTABLE_PUBLIC_POOL_029.csv"),
            "zcode-training-010/PIPELINE.json": sha_file(D / "zcode-training-010" / "PIPELINE.json"),
        },
        "template_sha256": {f: sha_file(TEMPLATE / f) for f in ("public_train.py", "frontend.py", "model_x1.py")},
        "built_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    (HERE / "PURE_PUBLIC_PACKAGE_030.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                                       encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("rows", "audio_bytes", "tar", "by_usage", "by_source")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
