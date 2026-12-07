"""Refresh current fixed prompts while preserving every compiled media title."""

import hashlib
import json
import re
from pathlib import Path

from compile_media_titles import NanoG2P, TARGET, compile_entry, encode, media_names, parse_blob


def main():
    main_dir = Path(__file__).resolve().parent / "main"
    app = (main_dir / "app_main.c").read_text(encoding="utf-8")
    header = (main_dir / "m31_router.h").read_text(encoding="utf-8")
    defines = {}
    for key, value in re.findall(r'^#define (M31_[A-Z_]+) ("[^"]+")', header, re.M):
        defines.setdefault(key, set()).add(json.loads(value))
    block = app.split("static phrase_t g_phrases[]", 1)[1].split("#define PHRASE_MAX", 1)[0]
    fixed = set()
    for value in re.findall(r'^\s*\{"[^"]+",\s*("[^"]+"|M31_[A-Z_]+)', block, re.M):
        fixed.update({json.loads(value)} if value.startswith('"') else defines[value])
    original = TARGET.read_bytes()
    rows, errors = parse_blob(original)
    entries = {row["key"]: row["chunks"] for row in rows}
    if errors or len(rows) != len(entries):
        raise ValueError("Invalid source pronunciation table")
    front = NanoG2P()
    added = {}
    for text in sorted(fixed - entries.keys()):
        chunks, _ = compile_entry(text, front)
        added[text] = [{key: chunk[key] for key in ("ids", "pause_ms")} for chunk in chunks]
    merged = entries | added
    payload = encode(sorted(merged.items(), key=lambda item: item[0].encode("utf-8")))
    restored, errors = parse_blob(payload)
    names = media_names()
    if errors or {row["key"]: row["chunks"] for row in restored} != merged:
        raise ValueError("Pronunciation table round-trip failed")
    if len(names) != 1650 or any(name not in merged for _, _, name in names) or fixed - merged.keys():
        raise ValueError("Incomplete catalog title or prompt set")
    TARGET.write_bytes(payload)
    report = {"titles": len(names), "fixed_prompt_variants": len(fixed), "entries": len(merged),
              "added": list(added), "sha256": hashlib.sha256(payload).hexdigest()}
    TARGET.with_name("final-tts-receipt.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
