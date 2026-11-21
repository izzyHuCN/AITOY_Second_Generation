#!/usr/bin/env python3
"""A/B the pinned clean-int4 BabyTalk model against the upstream noisy-int4 model.

Read-only w.r.t. english/: the alternate engine module is a copy that only
changes the model path/SHA. No device, microphone, serial or flash access.
"""
from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path

ROOT = Path(r"C:\AITOY_NEW\Second_Generation")
ENG = ROOT / "english"
CAP = ENG / "output" / "asr-captures"
OUT = Path(__file__).resolve().parent
NOISY = ROOT / "english" / "vendor" / "babytalk-25c9a73b1d54a48b649b781572ac37fdad761d80" / "models" / "citrinet256_noisy_int4.mmrt"
NOISY_SHA = "39a875c9a494efa1afc51d6be7c34564d8339ffc9752b5100d830312c5995edf"
SESSIONS = [
    "89373eaf03bc4c03b85b675aa6999177",
    "a6d3498015fc4992b072389ac40fd09b",
]

sys.path.insert(0, str(ENG))
import engines as clean_mod  # noqa: E402
from engines import read_wav  # noqa: E402


def load_alt():
    spec = importlib.util.spec_from_file_location("engines_alt", OUT / "engines_alt.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.ROOT = ENG
    mod.MODEL_FILE = NOISY.name
    mod.MODEL_PATH = NOISY
    mod.MODEL_SHA_OVERRIDE = NOISY_SHA
    return mod


def collect():
    rows = []
    for session in SESSIONS:
        for wav in sorted((CAP / session).glob("*.wav")):
            rows.append((session, wav))
    return rows


def run(engine, rows):
    out = []
    for session, wav in rows:
        pcm = read_wav(wav)
        text, stats = engine.asr(pcm)
        out.append({
            "session": session,
            "file": wav.name,
            "text": text,
            "asr_ms": round(float(stats.get("asr_ms", 0.0)), 2),
            "duration_s": round(len(pcm) / 16000.0, 3),
        })
    return out


def main():
    if not NOISY.is_file():
        raise SystemExit(f"missing noisy model: {NOISY}")
    rows = collect()
    if not rows:
        raise SystemExit("no capture WAVs found")
    print(f"captures: {len(rows)}")

    clean = clean_mod.Engines()
    try:
        clean_rows = run(clean, rows)
    finally:
        clean.close()

    alt_mod = load_alt()
    noisy = alt_mod.Engines()
    try:
        noisy_rows = run(noisy, rows)
    finally:
        noisy.close()

    merged = []
    for a, b in zip(clean_rows, noisy_rows):
        merged.append({**a, "clean": a["text"], "noisy": b["text"], "noisy_asr_ms": b["asr_ms"]})
    (OUT / "ab_26.json").write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = ["# Clean vs noisy int4 on real captures", "", "| file | clean | noisy |", "|---|---|---|"]
    for row in merged:
        lines.append(f"| {row['file']} | {row['clean']} | {row['noisy']} |")
    (OUT / "AB_26.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    for row in merged:
        print(f"{row['file']}\t{row['clean']}\t{row['noisy']}")
    print(f"wrote {OUT / 'ab_26.json'}")


if __name__ == "__main__":
    raise SystemExit(main())
