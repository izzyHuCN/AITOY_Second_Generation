#!/usr/bin/env python3
"""Build FROZEN_RUNTIME_029 from the frozen 028 baseline.

EN-A1-029 closes the PC barge-in command surface observed on 2026-11-24:
exact/finite command matching without prefix dispatch, story-only monitoring
for voice replies, and a playback-reference window selected by microphone
capture time.  No card content, model, microphone or serial device is touched.
"""
import datetime, hashlib, json, pathlib

ROOT = pathlib.Path(r"C:\AITOY_NEW\Second_Generation")
HERE = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "transition-20261121/en-a1-028/FROZEN_RUNTIME_028.json"
OUT = HERE / "FROZEN_RUNTIME_029.json"
CHANGED = [
    "english/bargein.py",
    "english/holiday_audio.py",
    "english/holiday_runtime.py",
    "english/run.ps1",
]


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1048576), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    frozen = json.loads(SOURCE.read_text(encoding="utf8"))
    frozen["release"] = "EN-A1-029"
    frozen["frozen_at"] = datetime.datetime.now().astimezone().isoformat()
    frozen["changed_runtime_files"] = CHANGED
    frozen["supersedes"] = "EN-A1-028"
    frozen["bargein_note"] = (
        "PC-only full-duplex prototype: command matching is exact over a finite "
        "allow-list plus one bounded Continue repair; no startswith dispatch. "
        "Only story playback starts a voice monitor for a reply, while music and "
        "catalog-story playback keep their explicit monitors. The playback "
        "reference for AEC is selected by microphone capture time, not by the "
        "newest tail. The S3 path remains unchanged and must not claim this prototype."
    )
    existing = {item["path"]: item for item in frozen["files"]}
    for relative in CHANGED:
        path = ROOT / relative
        if not path.is_file():
            raise SystemExit("Changed file missing: " + relative)
        item = existing.get(relative)
        if item is None:
            item = {"path": relative}
            frozen["files"].append(item)
            existing[relative] = item
        item["bytes"] = path.stat().st_size
        item["sha256"] = sha(path)
    frozen["files"].sort(key=lambda item: item["path"])
    OUT.write_text(json.dumps(frozen, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print("written", OUT, "files", len(frozen["files"]), "changed", len(CHANGED))


if __name__ == "__main__":
    main()
