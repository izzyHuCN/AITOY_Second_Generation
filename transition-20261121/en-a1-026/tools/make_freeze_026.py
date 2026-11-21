#!/usr/bin/env python3
"""Build FROZEN_RUNTIME_026 from the frozen 025 baseline.

EN-A1-026 changes only the English greeting-repair regex and the verifier pointer.
Every other frozen input keeps its 025 hash.  Software-only: no card content, no
model, no hardware, no audio device.
"""
import datetime, hashlib, json, pathlib

ROOT = pathlib.Path(r"C:\AITOY_NEW\Second_Generation")
HERE = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "transition-20261121/en-a1-025/FROZEN_RUNTIME_025.json"
OUT = HERE / "FROZEN_RUNTIME_026.json"
CHANGED = [
    "english/holiday_dialogue.py",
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
    frozen["release"] = "EN-A1-026"
    frozen["frozen_at"] = datetime.datetime.now().astimezone().isoformat()
    frozen["changed_runtime_files"] = CHANGED
    frozen["supersedes"] = "EN-A1-025"
    frozen["hello_variant_note"] = (
        "A1-026 repairs repeated-letter hello spellings (helllo/helloo/hellllo) "
        "as a whole-utterance social greeting; no command prefix is repaired."
    )
    updated = set()
    for item in frozen["files"]:
        if item["path"] in CHANGED:
            path = ROOT / item["path"]
            if not path.is_file():
                raise SystemExit("Changed file missing: " + item["path"])
            item["bytes"] = path.stat().st_size
            item["sha256"] = sha(path)
            updated.add(item["path"])
    missing = set(CHANGED) - updated
    if missing:
        raise SystemExit("Changed file not in freeze: %r" % sorted(missing))
    frozen["files"].sort(key=lambda item: item["path"])
    OUT.write_text(json.dumps(frozen, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print("written", OUT, "files", len(frozen["files"]), "changed", len(updated))


if __name__ == "__main__":
    main()
