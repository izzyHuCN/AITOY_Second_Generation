import hashlib
import json
import os
from pathlib import Path

SRC = Path(r"C:\AITOY_NEW\Second_Generation\production_library\user-test-014")
DST = Path("E:/")
OVERLAY = Path(r"C:\AITOY_NEW\Second_Generation\zcode-software-review-20261206\qa-expansion\common\qa\index.json")
OUT = Path(__file__).with_name("CARD_COPY_VERIFY.json")
EXCLUDE = {"System Volume Information"}


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def files(root):
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE]
        for name in filenames:
            p = Path(dirpath) / name
            rel = p.relative_to(root).as_posix()
            out[rel] = p
    return out


src = files(SRC)
dst = files(DST)
missing = sorted(set(src) - set(dst))
extra = sorted(set(dst) - set(src))
size_bad = []
hash_bad = []
for rel in sorted(set(src) & set(dst)):
    a, b = src[rel], dst[rel]
    if rel == "common/qa/index.json":
        # The overlay index is intentionally larger than the 014 original.
        if sha(OVERLAY) != sha(b):
            hash_bad.append(rel)
        continue
    if a.stat().st_size != b.stat().st_size:
        size_bad.append(rel)
        continue
    if sha(a) != sha(b):
        hash_bad.append(rel)

overlay_rel = "common/qa/index.json"
report = {
    "source": str(SRC),
    "destination": str(DST),
    "source_files": len(src),
    "destination_files": len(dst),
    "source_bytes": sum(p.stat().st_size for p in src.values()),
    "destination_bytes": sum(p.stat().st_size for p in dst.values()),
    "qa_overlay_applied": overlay_rel in dst and sha(OVERLAY) == sha(dst[overlay_rel]),
    "qa_overlay_sha256": sha(OVERLAY),
    "qa_overlay_size_delta": dst[overlay_rel].stat().st_size - src[overlay_rel].stat().st_size if overlay_rel in dst else None,
    "missing": missing,
    "extra": extra,
    "size_bad": size_bad,
    "hash_bad": hash_bad,
    "ok": not missing and not extra and not size_bad and not hash_bad,
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({k: report[k] for k in [
    "source_files", "destination_files", "source_bytes", "destination_bytes",
    "qa_overlay_applied", "qa_overlay_size_delta", "missing", "extra",
    "size_bad", "hash_bad", "ok"
]}, ensure_ascii=False, indent=2))
