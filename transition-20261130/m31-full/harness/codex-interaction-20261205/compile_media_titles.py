"""Append the 1650 media call names to the candidate TTS table.

The router builds media confirmations as "<call name>|Please say yes or no.".
The embedded table only carried fixed prompts and holiday lines, so the call
name hit MISSING_TEXT and the confirmation fell back to a generic sentence.
This script compiles every unique call name from media_index.bin into the same
M31TTS01 table used by the firmware (grouped after the existing entries and
sorted by UTF-8), with a byte-for-byte round-trip check before writing.
"""

import hashlib
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HARNESS = HERE.parent
DIALOGUE = HARNESS / "dialogue"
MEDIA = HARNESS / "media" / "media_index.bin"
TARGET = HERE / "main" / "voice-candidate" / "holiday_compiled.bin"
sys.path.insert(0, str(DIALOGUE))
sys.path.insert(0, r"C:\AITOY_NEW\Second_Generation\.tmp\voice-058\runtime")
from gen_holiday_compiled import NanoG2P, compile_entry, encode
from verify_holiday_compiled import parse_blob

RAW_ENTRY = struct.Struct("<HBBIIIIII")
POOL = 12


def media_names():
    data = MEDIA.read_bytes()
    if data[:8] != b"M31IDX01":
        raise ValueError("bad media index magic")
    count, = struct.unpack_from("<I", data, 8)
    pool_at = POOL + count * RAW_ENTRY.size
    pool = data[pool_at:]
    names = []
    for i in range(count):
        number, kind, flags, call_off, title_off, author_off, path_off, aliases_off, duration_ms = \
            RAW_ENTRY.unpack_from(data, POOL + i * RAW_ENTRY.size)
        end = pool.find(b"\0", call_off)
        if end < 0:
            raise ValueError(f"unterminated call name at entry {i}")
        name = pool[call_off:end].decode("utf-8")
        if name:
            names.append((kind, number, name))
    return names


def main():
    names = media_names()
    base, issues = parse_blob(TARGET.read_bytes())
    if issues:
        raise ValueError(issues)
    entries = {row["key"]: [{key: chunk[key] for key in ("ids", "pause_ms")}
                            for chunk in row["chunks"]] for row in base}
    if len(entries) != len(base):
        raise ValueError("duplicate keys in base table")
    todo = []
    for kind, number, name in names:
        if name not in entries and (kind, number, name) not in todo:
            todo.append((kind, number, name))
    front = NanoG2P()
    added = {}
    warnings = []
    for kind, number, name in todo:
        chunks, notes = compile_entry(name, front)
        warnings.extend(notes)
        if any(not 2 <= len(row["ids"]) <= 60 for row in chunks):
            raise ValueError(f"bad chunk size for {name!r}: {[len(row['ids']) for row in chunks]}")
        added[name] = [{key: row[key] for key in ("ids", "pause_ms")} for row in chunks]
    merged = entries | added
    encoded = encode(sorted(merged.items(), key=lambda item: item[0].encode("utf-8")))
    restored, issues = parse_blob(encoded)
    expected = {key: value for key, value in merged.items()}
    actual = {row["key"]: [{k: c[k] for k in ("ids", "pause_ms")} for c in row["chunks"]]
              for row in restored}
    if issues or actual != expected:
        raise ValueError(f"round-trip failed: issues={issues}")
    TARGET.write_bytes(encoded)
    receipt = {
        "target": str(TARGET),
        "bytes": len(encoded),
        "sha256": hashlib.sha256(encoded).hexdigest(),
        "base_entries": len(base),
        "media_names": len(names),
        "added": len(added),
        "total_entries": len(merged),
        "warnings": warnings,
        "round_trip_ok": True,
    }
    (HERE / "media_titles_receipt.json").write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
