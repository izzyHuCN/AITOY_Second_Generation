#!/usr/bin/env python3
"""Compare a gh release assets JSON dump with package.json; no network."""
import hashlib, json, pathlib, sys

BASE = pathlib.Path(r"C:\AITOY_BACKUPS\SG_20261120_021\release")
package = json.loads((BASE / "package.json").read_text(encoding="utf8"))
release = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
assets = {row["name"]: row for row in release["assets"]}
expected = {row["name"]: row for row in package["parts"]}
expected["package.json"] = {"name": "package.json", "bytes": (BASE / "package.json").stat().st_size,
                            "sha256": hashlib.sha256((BASE / "package.json").read_bytes()).hexdigest()}
bad = []
for name, row in expected.items():
    got = assets.get(name)
    if got is None:
        bad.append((name, "missing", None))
        continue
    want = row.get("bytes", row.get("size"))
    if got.get("size") != want:
        bad.append((name, "size", (want, got.get("size"))))
    digest = (got.get("digest") or "").removeprefix("sha256:")
    if digest != row["sha256"]:
        bad.append((name, "sha256", (row["sha256"], digest)))
extra = sorted(set(assets) - set(expected))
print(json.dumps({"expected": len(expected), "present": len(assets), "bad": bad, "extra": extra}, indent=2))
raise SystemExit(1 if bad or extra else 0)
