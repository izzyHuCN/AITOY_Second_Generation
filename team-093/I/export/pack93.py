"""093 I: build candidate A093.BIN (and a 10-clip sample pack) from 092/voice WAVs.

Layout mirrors the 087 card pack (512-byte header, 512-aligned raw PCM16 LE mono 24 kHz clips,
per-clip SHA-256 over PCM only), with new magic AI093PCM and 7000 slots.

Read-only on 092/087. Writes only under 093/I/.
Run: python -B I/export/pack93.py [--full-only]
"""
from __future__ import annotations
import array
import csv
import hashlib
import json
import os
import struct
import sys
import time
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
I_ROOT = HERE.parent
D0 = I_ROOT.parent.parent
VOICE = D0 / "092" / "voice"
SLOTS_CSV = HERE / "slots.csv"
FULL_PACK = HERE / "A093.BIN"
FULL_ENTRIES_JSON = HERE / "entries.json"
FULL_ENTRIES_CSV = HERE / "entries.csv"
SAMPLE_PACK = HERE / "A093_SAMPLE.BIN"
SAMPLE_SLOTS_CSV = HERE / "sample_slots.csv"
SAMPLE_ENTRIES_JSON = HERE / "sample_entries.json"
SAMPLE_ENTRIES_CSV = HERE / "sample_entries.csv"

MAGIC = b"AI093PCM"          # 8 bytes
SAMPLE_RATE = 24000
HEADER_BYTES = 512
ALIGN = 512
ENTRY_FIELDS = ["slot", "id", "answer_id", "offset", "samples", "bytes", "peak", "sha256"]
SLOT_FIELDS = ["slot", "id", "answer_id", "sha256", "samples", "wav_rel"]


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def read_csv(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_slots_csv(rows, path: Path) -> bytes:
    lines = [",".join(SLOT_FIELDS) + "\n"]
    for r in rows:
        lines.append(",".join(str(r[f]) for f in SLOT_FIELDS) + "\n")
    data = "".join(lines).encode("utf-8")
    path.write_bytes(data)
    return data


def canonical_entries(entries) -> bytes:
    return json.dumps(entries, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def write_entries_csv(entries, path: Path):
    lines = [",".join(ENTRY_FIELDS) + "\n"]
    for e in entries:
        lines.append(",".join(str(e[f]) for f in ENTRY_FIELDS) + "\n")
    path.write_bytes("".join(lines).encode("utf-8"))


def build_pack(rows, slots_csv_bytes: bytes, out_path: Path, entries_json_path: Path,
               entries_csv_path: Path, magic: bytes = MAGIC):
    """Pack rows in the given order. Offsets are uint32 LE; clip PCM is raw int16 LE mono 24 kHz."""
    assert magic == MAGIC
    assert 1 <= len(rows) <= 7000
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_name(out_path.name + ".tmp")
    entries = []
    try:
        with open(tmp, "wb") as f:
            f.write(bytes(HEADER_BYTES))
            for i, r in enumerate(rows):
                wav_rel = r["wav_rel"]
                wav_path = VOICE / wav_rel
                samples = int(r["samples"])
                with wave.open(str(wav_path), "rb") as w:
                    assert w.getnchannels() == 1 and w.getsampwidth() == 2, r["id"]
                    assert w.getframerate() == SAMPLE_RATE and w.getcomptype() == "NONE", r["id"]
                    assert w.getnframes() == samples, r["id"]
                    pcm = w.readframes(samples)
                assert len(pcm) == samples * 2, r["id"]
                h = sha_bytes(pcm)
                assert h == r["sha256"], (r["id"], "source PCM sha mismatch")
                a = array.array("h")
                a.frombytes(pcm)
                if sys.byteorder != "little":
                    a.byteswap()
                peak = max(max(a), -min(a)) if a else 0
                offset = f.tell()
                assert offset % ALIGN == 0 and offset <= 0xFFFFFFFF, offset
                assert offset + len(pcm) <= 0xFFFFFFFF, offset
                assert offset >= HEADER_BYTES and len(pcm) > 0, r["id"]
                f.write(pcm)
                pad = (-len(pcm)) % ALIGN
                if pad:
                    f.write(bytes(pad))
                entries.append(dict(
                    slot=int(r["slot"]), id=r["id"], answer_id=r["answer_id"],
                    offset=offset, samples=samples, bytes=len(pcm), peak=peak, sha256=h,
                ))
                if (i + 1) % 1000 == 0:
                    print(f"packed {i + 1}/{len(rows)}", flush=True)
            size = f.tell()
            assert size <= 0xFFFFFFFF, size
            entries_json = canonical_entries(entries)
            header = (magic + struct.pack("<III", len(entries), SAMPLE_RATE, size)
                      + hashlib.sha256(slots_csv_bytes).digest()
                      + hashlib.sha256(entries_json).digest())
            assert len(header) == 84
            header = header.ljust(HEADER_BYTES, b"\x00")
            f.seek(0)
            f.write(header)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, out_path)
    except BaseException:
        try:
            tmp.unlink()
        except FileNotFoundError:
            pass
        raise

    entries_json_path.write_bytes(entries_json)
    if entries_csv_path is not None:
        write_entries_csv(entries, entries_csv_path)
    with open(out_path, "rb") as hf:
        header_sha = sha_bytes(hf.read(HEADER_BYTES))
    summary = dict(
        file=out_path.name, bytes=size, sha256=sha_file(out_path), header_sha256=header_sha,
        magic=magic.decode("ascii"), slots=len(entries),
        payload_bytes=sum(e["bytes"] for e in entries),
        padding_bytes=size - HEADER_BYTES - sum(e["bytes"] for e in entries),
        header_bytes=HEADER_BYTES, alignment=ALIGN, sample_rate=SAMPLE_RATE,
        slots_csv_sha256=sha_bytes(slots_csv_bytes),
        entries_json_sha256=sha_bytes(entries_json),
        max_clip_bytes=max(e["bytes"] for e in entries),
    )
    return summary


def choose_sample_rows(rows):
    """10 deterministic slots spread by duration (includes shortest and longest)."""
    ordered = sorted(rows, key=lambda r: (int(r["samples"]), int(r["slot"])))
    n = len(ordered)
    picked = []
    for i in range(10):
        idx = round(i * (n - 1) / 9)
        slot = int(ordered[idx]["slot"])
        if slot not in picked:
            picked.append(slot)
    picked = sorted(picked)
    return [r for r in rows if int(r["slot"]) in picked]


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    full_only = "--full-only" in argv
    t0 = time.perf_counter()
    rows = read_csv(SLOTS_CSV)
    assert len(rows) == 7000 and len({r["id"] for r in rows}) == 7000
    assert [int(r["slot"]) for r in rows] == list(range(1, 7001))
    slots_csv_bytes = SLOTS_CSV.read_bytes()

    summary = dict(full=build_pack(rows, slots_csv_bytes, FULL_PACK, FULL_ENTRIES_JSON, FULL_ENTRIES_CSV))
    if not full_only:
        srows = choose_sample_rows(rows)
        assert len(srows) == 10
        sample_slots_bytes = write_slots_csv(srows, SAMPLE_SLOTS_CSV)
        ssum = build_pack(srows, sample_slots_bytes, SAMPLE_PACK, SAMPLE_ENTRIES_JSON, SAMPLE_ENTRIES_CSV)
        ssum["sample_slots"] = [int(r["slot"]) for r in srows]
        ssum["slots_csv"] = SAMPLE_SLOTS_CSV.name
        summary["sample"] = ssum

    summary["elapsed_s"] = round(time.perf_counter() - t0, 2)
    (I_ROOT / "tmp" / "pack_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
