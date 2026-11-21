#!/usr/bin/env python3
"""Build FROZEN_RUNTIME_025 from the frozen 024 baseline.

EN-A1-025 changes only the English dialogue/grammar/runtime files listed below.
Every other frozen input keeps its 024 hash.  This is a software-only batch:
no card content, no model, no hardware, no audio device.
"""
import datetime, hashlib, json, pathlib

ROOT = pathlib.Path(r"C:\AITOY_NEW\Second_Generation")
HERE = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "transition-20261120/en-match-024/FROZEN_RUNTIME_024.json"
OUT = HERE / "FROZEN_RUNTIME_025.json"
CHANGED = [
    "english/holiday_dialogue.py",
    "english/holiday_runtime.py",
    "english/hotword_spot.py",
    "english/media_names.py",
    "english/router.py",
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
    frozen["release"] = "EN-A1-025"
    frozen["frozen_at"] = datetime.datetime.now().astimezone().isoformat()
    frozen["changed_runtime_files"] = CHANGED
    frozen["supersedes"] = "EN-MATCH-024"
    frozen["a1_grammar_note"] = (
        "A1 bounds acoustic title candidates (48), acoustic number candidates (256), "
        "adds 1..1000 number words, and completes basic social/holiday repair replies."
    )
    frozen["goodnight_note"] = (
        "good night/goodnight/night night/good nite close with a dedicated "
        "Good night! Sleep well. notice; ordinary farewells keep the generic close."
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
