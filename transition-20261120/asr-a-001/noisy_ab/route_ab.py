#!/usr/bin/env python3
"""Route clean and noisy transcripts through the current dialogue router."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(r"C:\AITOY_NEW\Second_Generation")
ENG = ROOT / "english"
sys.path.insert(0, str(ENG))
from holiday_dialogue import HolidayDialogue  # noqa: E402

IN = Path(__file__).resolve().parent / "ab_26.json"
OUT = Path(__file__).resolve().parent / "route_ab.json"


def route_one(d, text):
    d.clear()
    r = d.route(text, input_mode="asr_final")
    return {
        "action": r.get("action"),
        "decision": r.get("decision"),
        "id": r.get("story_id") or r.get("music_id"),
        "requires_confirmation": bool(r.get("requires_confirmation")),
        "number_repaired": bool(r.get("number_repaired")),
    }


def main():
    rows = json.loads(IN.read_text(encoding="utf-8"))
    d = HolidayDialogue(str(ROOT / "production_library/user-test-011"), holiday="christmas")
    out = []
    for row in rows:
        clean = route_one(d, row["clean"])
        noisy = route_one(d, row["noisy"])
        out.append({**row, "clean_route": clean, "noisy_route": noisy})
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for row in out:
        print(f"{row['file']}\t{row['clean']}\t{row['clean_route']}\t{row['noisy']}\t{row['noisy_route']}")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    raise SystemExit(main())
