#!/usr/bin/env python3
"""Build FROZEN_RUNTIME_027 from the frozen 026 baseline.

EN-A1-027 adds the PC barge-in prototype and the A1b damaged-holiday scan.
No card content, model, hardware, microphone or serial device is touched.
"""
import datetime, hashlib, json, pathlib

ROOT = pathlib.Path(r"C:\AITOY_NEW\Second_Generation")
HERE = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "transition-20261121/en-a1-026/FROZEN_RUNTIME_026.json"
OUT = HERE / "FROZEN_RUNTIME_027.json"
CHANGED = [
    "english/bargein.py",
    "english/holiday_app.py",
    "english/holiday_audio.py",
    "english/holiday_dialogue.py",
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
    frozen["release"] = "EN-A1-027"
    frozen["frozen_at"] = datetime.datetime.now().astimezone().isoformat()
    frozen["changed_runtime_files"] = CHANGED
    frozen["supersedes"] = "EN-A1-026"
    frozen["a1b_note"] = (
        "A1b scans the whole final ASR utterance for a bounded 1-3 token damaged "
        "holiday word; story requests confirm the proposed holiday before playback. "
        "A missing final s is allowed only for story/holiday context and only for "
        "keys of four or more characters."
    )
    frozen["bargein_note"] = (
        "PC-only full-duplex prototype: stop pauses at the current PCM position, "
        "continue resumes that position, bye bye/goodbye closes talk and music "
        "silently. The S3 path remains unchanged and must not claim this prototype."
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
