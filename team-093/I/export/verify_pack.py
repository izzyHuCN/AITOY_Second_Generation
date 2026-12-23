"""093 I: host-side read-only verification of A093.BIN / A093_SAMPLE.BIN and negative tests.

Reads the pack exactly like the old card reader does for audio: seek to clip offset, then read in
<=8 KiB blocks (blockRead87 uses an 8 KiB DMA buffer), hash the exact PCM bytes, and compare with
the per-clip SHA-256. Padding and header are checked separately.

Run: python -B I/export/verify_pack.py
Writes only 093/I/export/verification.json and temporary files under 093/I/tmp/negtest/.
"""
from __future__ import annotations
import array
import csv
import hashlib
import io
import json
import os
import platform
import random
import shutil
import struct
import sys
import time
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
I_ROOT = HERE.parent
D0 = I_ROOT.parent.parent
VOICE = D0 / "092" / "voice"
FULL_PACK = HERE / "A093.BIN"
FULL_SLOTS = HERE / "slots.csv"
FULL_ENTRIES = HERE / "entries.json"
SAMPLE_PACK = HERE / "A093_SAMPLE.BIN"
SAMPLE_SLOTS = HERE / "sample_slots.csv"
SAMPLE_ENTRIES = HERE / "sample_entries.json"
OUT_JSON = HERE / "verification.json"

MAGIC = b"AI093PCM"
SAMPLE_RATE = 24000
HEADER_BYTES = 512
ALIGN = 512
BLOCK = 8192
RNG_SEED = 930093
SLOT_FIELDS = ["slot", "id", "answer_id", "sha256", "samples", "wav_rel"]
ENTRY_FIELDS = ["slot", "id", "answer_id", "offset", "samples", "bytes", "peak", "sha256"]
TMP = I_ROOT / "tmp" / "negtest"


class PackError(Exception):
    pass


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def canonical_entries(entries) -> bytes:
    return json.dumps(entries, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def slots_csv_bytes(rows) -> bytes:
    lines = [",".join(SLOT_FIELDS) + "\n"]
    for r in rows:
        lines.append(",".join(str(r[f]) for f in SLOT_FIELDS) + "\n")
    return "".join(lines).encode("utf-8")


def parse_slots_bytes(data: bytes):
    text = data.decode("utf-8")
    r = csv.reader(io.StringIO(text, newline=""))
    header = next(r, None)
    if header != SLOT_FIELDS:
        raise PackError(f"slots.csv columns mismatch: {header}")
    rows = []
    for row in r:
        if len(row) != len(SLOT_FIELDS):
            raise PackError("slots.csv row width mismatch")
        d = dict(zip(SLOT_FIELDS, row))
        d["slot"] = int(d["slot"])
        d["samples"] = int(d["samples"])
        rows.append(d)
    return rows


def parse_header(raw: bytes, expected_magic: bytes = MAGIC):
    if len(raw) != HEADER_BYTES:
        raise PackError("header too short")
    if raw[:8] != expected_magic:
        raise PackError(f"bad magic: {raw[:8]!r} (expected {expected_magic!r})")
    slots, rate, size = struct.unpack_from("<III", raw, 8)
    return dict(slots=slots, sample_rate=rate, size=size,
                slots_sha=raw[20:52].hex(), entries_sha=raw[52:84].hex(),
                reserved_zero=all(b == 0 for b in raw[84:]))


def read_clip_blockwise(f, offset: int, nbytes: int, block: int = BLOCK):
    """Same access pattern as old blockRead87: lseek(offset) then sequential reads <= 8192 bytes."""
    f.seek(offset)
    h = hashlib.sha256()
    remaining = nbytes
    chunks = 0
    while remaining > 0:
        n = min(block, remaining)
        data = f.read(n)
        if len(data) != n:
            raise PackError(f"short read at offset {offset}: got {len(data)} of {n}")
        h.update(data)
        remaining -= n
        chunks += 1
    return h.hexdigest(), chunks


def build_lookup(entries):
    by_slot = {}
    by_id = {}
    for e in entries:
        by_slot[e["slot"]] = e
        by_id[e["id"]] = e

    def lookup_slot(slot):
        if isinstance(slot, bool) or not isinstance(slot, int) or slot not in by_slot:
            raise PackError(f"slot out of range: {slot!r}")
        return by_slot[slot]

    def lookup_id(ident):
        if not isinstance(ident, str) or ident not in by_id:
            raise PackError(f"unknown id: {ident!r}")
        return by_id[ident]
    return lookup_slot, lookup_id


def verify_pack(pack_path: Path, slots_path: Path, entries_path: Path, *,
                require_contiguous: bool = True, expected_magic: bytes = MAGIC,
                do_random: bool = True, seed: int = RNG_SEED, do_source_recheck: bool = False,
                deep_read: bool = True):
    t0 = time.perf_counter()
    pack_path, slots_path, entries_path = Path(pack_path), Path(slots_path), Path(entries_path)
    if not pack_path.is_file():
        raise PackError(f"missing pack file: {pack_path.name}")
    if not slots_path.is_file():
        raise PackError(f"missing slots file: {slots_path.name}")
    if not entries_path.is_file():
        raise PackError(f"missing entries file: {entries_path.name}")
    size = pack_path.stat().st_size
    if size == 0:
        raise PackError("empty pack file (0 bytes)")
    if size < HEADER_BYTES:
        raise PackError(f"pack too small: {size} bytes")

    with open(pack_path, "rb") as f:
        raw_header = f.read(HEADER_BYTES)
    hdr = parse_header(raw_header, expected_magic)
    if hdr["sample_rate"] != SAMPLE_RATE:
        raise PackError(f"sample rate {hdr['sample_rate']} != {SAMPLE_RATE}")
    if hdr["size"] != size:
        raise PackError(f"header size {hdr['size']} != file size {size}")
    if not hdr["reserved_zero"]:
        raise PackError("header reserved bytes not zero")
    if size > 0xFFFFFFFF:
        raise PackError("pack size exceeds uint32 offset range")

    slots_bytes = slots_path.read_bytes()
    entries_bytes = entries_path.read_bytes()
    if sha_bytes(slots_bytes) != hdr["slots_sha"]:
        raise PackError("slots.csv sha256 mismatch vs header")
    if sha_bytes(entries_bytes) != hdr["entries_sha"]:
        raise PackError("entries.json sha256 mismatch vs header")

    slots_rows = parse_slots_bytes(slots_bytes)
    entries = json.loads(entries_bytes.decode("utf-8"))
    if canonical_entries(entries) != entries_bytes:
        raise PackError("entries.json is not canonical")
    if not isinstance(entries, list) or len(entries) == 0:
        raise PackError("entries empty")
    if hdr["slots"] != len(entries):
        raise PackError(f"header slots {hdr['slots']} != entries {len(entries)}")
    if len(slots_rows) != len(entries):
        raise PackError(f"slots rows {len(slots_rows)} != entries {len(entries)}")

    seen_ids, seen_aids, seen_shas = set(), set(), set()
    slots_list = []
    for i, (s, e) in enumerate(zip(slots_rows, entries, strict=True)):
        if i > 0 and s["slot"] <= slots_list[-1]:
            raise PackError(f"slots not strictly ascending at row {i}")
        slots_list.append(s["slot"])
        if not (1 <= s["slot"] <= 7000):
            raise PackError(f"slot out of range: {s['slot']}")
        if s["id"] in seen_ids or s["answer_id"] in seen_aids or s["sha256"] in seen_shas:
            raise PackError(f"duplicate id/answer_id/sha at slot {s['slot']}")
        seen_ids.add(s["id"]); seen_aids.add(s["answer_id"]); seen_shas.add(s["sha256"])
        if any(k not in e for k in ENTRY_FIELDS):
            raise PackError(f"entry missing fields at row {i}")
        for k in ("slot", "id", "answer_id", "samples", "sha256"):
            if e[k] != s[k]:
                raise PackError(f"slot/entries mismatch ({k}) at row {i}: {e[k]!r} != {s[k]!r}")
        if e["bytes"] != e["samples"] * 2:
            raise PackError(f"bytes != samples*2 at slot {s['slot']}")
        if e["samples"] <= 0:
            raise PackError(f"samples not positive at slot {s['slot']}")
    if require_contiguous and slots_list != list(range(1, len(entries) + 1)):
        raise PackError("slots are not contiguous 1..N")

    # Layout checks (uint32 offsets, 512B alignment, bounds, no gaps/overlaps, padding zero later)
    expected = HEADER_BYTES
    for i, e in enumerate(entries):
        off, nb, smp = e["offset"], e["bytes"], e["samples"]
        if not all(isinstance(v, int) and not isinstance(v, bool) for v in (off, nb, smp)):
            raise PackError(f"non-integer offset/length at slot {e['slot']}")
        if off > 0xFFFFFFFF or smp > 0xFFFFFFFF:
            raise PackError(f"offset/samples exceed uint32 at slot {e['slot']}")
        if off % ALIGN != 0:
            raise PackError(f"offset not 512-aligned at slot {e['slot']}: {off}")
        if off < HEADER_BYTES:
            raise PackError(f"offset inside header at slot {e['slot']}: {off}")
        if off + nb > size:
            raise PackError(f"out of bounds at slot {e['slot']}: {off}+{nb} > {size}")
        if off != expected:
            raise PackError(f"layout gap/overlap at slot {e['slot']}: offset {off} expected {expected}")
        expected = off + ((-nb) % ALIGN) + nb
    if expected != size:
        raise PackError(f"trailing bytes: layout end {expected} != file size {size}")

    stats = dict(slots=len(entries), pack_bytes=size, payload_bytes=0, padding_bytes=0,
                 sequential_chunks=0, cross_8k_clips=0, start_8192_aligned_clips=0,
                 first_slot=None, last_slot=None)
    # Full sequential verification in slot order with <= 8 KiB reads, plus padding checks
    with open(pack_path, "rb") as f:
        for e in entries:
            off, nb = e["offset"], e["bytes"]
            h, chunks = read_clip_blockwise(f, off, nb)
            if h != e["sha256"]:
                raise PackError(f"PCM sha256 mismatch at slot {e['slot']} ({e['id']})")
            stats["sequential_chunks"] += chunks
            stats["payload_bytes"] += nb
            pad = (-nb) % ALIGN
            if pad:
                f.seek(off + nb)
                pb = f.read(pad)
                if pb != bytes(pad):
                    raise PackError(f"non-zero padding at slot {e['slot']} (offset {off + nb})")
                stats["padding_bytes"] += pad
            if off // BLOCK != (off + nb - 1) // BLOCK:
                stats["cross_8k_clips"] += 1
            if off % BLOCK == 0:
                stats["start_8192_aligned_clips"] += 1
        first, last = entries[0], entries[-1]
        stats["first_slot"] = dict(slot=first["slot"], id=first["id"], offset=first["offset"],
                                   samples=first["samples"], bytes=first["bytes"], sha256=first["sha256"])
        stats["last_slot"] = dict(slot=last["slot"], id=last["id"], offset=last["offset"],
                                  samples=last["samples"], bytes=last["bytes"], sha256=last["sha256"])
    if stats["payload_bytes"] + stats["padding_bytes"] + HEADER_BYTES != size:
        raise PackError("byte accounting mismatch")

    # Full random-order verification (same 8 KiB chunk reads; each clip checked once)
    if do_random:
        rng = random.Random(seed)
        order = list(range(len(entries)))
        rng.shuffle(order)
        chunks_total = 0
        with open(pack_path, "rb") as f:
            for idx in order:
                e = entries[idx]
                h, chunks = read_clip_blockwise(f, e["offset"], e["bytes"])
                if h != e["sha256"]:
                    raise PackError(f"PCM sha256 mismatch (random order) at slot {e['slot']}")
                chunks_total += chunks
        stats["random_seed"] = seed
        stats["random_order_slots"] = len(order)
        stats["random_chunks"] = chunks_total

    # Re-read a small subset directly from the 092 WAV to prove pack bytes == source PCM
    if do_source_recheck:
        idxs = sorted(set([0, len(entries) // 2, len(entries) - 1]))
        rng = random.Random(seed + 1)
        idxs += rng.sample(range(len(entries)), k=min(5, len(entries)))
        checks = []
        for idx in sorted(set(idxs)):
            s = slots_rows[idx]
            with wave.open(str(VOICE / s["wav_rel"]), "rb") as w:
                pcm = w.readframes(w.getnframes())
            h = sha_bytes(pcm)
            with open(pack_path, "rb") as f:
                f.seek(entries[idx]["offset"])
                packed = f.read(entries[idx]["bytes"])
            if h != s["sha256"] or h != sha_bytes(packed):
                raise PackError(f"source WAV mismatch at slot {s['slot']}")
            checks.append(dict(slot=s["slot"], id=s["id"], sha256=h, wav_rel=s["wav_rel"]))
        stats["source_recheck"] = checks

    stats["elapsed_s"] = round(time.perf_counter() - t0, 3)
    return stats, entries, slots_rows, slots_bytes


# ---------- negative tests ----------

def _write_case(name, pack_bytes, slots_rows, entries, patch_header=True):
    d = TMP / name
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True, exist_ok=True)
    sb = slots_csv_bytes(slots_rows)
    eb = canonical_entries(entries)
    size = len(pack_bytes)
    header = (MAGIC + struct.pack("<III", len(entries), SAMPLE_RATE, size)
              + hashlib.sha256(sb).digest() + hashlib.sha256(eb).digest()).ljust(HEADER_BYTES, b"\x00")
    pb = bytearray(pack_bytes)
    if patch_header and len(pb) >= HEADER_BYTES:
        pb[:HEADER_BYTES] = header
    pack_path = d / "A093_SAMPLE.BIN"
    pack_path.write_bytes(bytes(pb))
    sp = d / "slots.csv"
    ep = d / "entries.json"
    sp.write_bytes(sb)
    ep.write_bytes(eb)
    return pack_path, sp, ep


def run_negative_tests():
    src_pack = SAMPLE_PACK.read_bytes()
    src_slots = parse_slots_bytes(SAMPLE_SLOTS.read_bytes())
    src_entries = json.loads(SAMPLE_ENTRIES.read_bytes())
    assert len(src_entries) == 10
    results = []
    if TMP.exists():
        shutil.rmtree(TMP)
    TMP.mkdir(parents=True, exist_ok=True)

    def expect_fail(name, expected_substr, pack_path, slots_path, entries_path, **kw):
        kw.setdefault("require_contiguous", False)
        try:
            verify_pack(pack_path, slots_path, entries_path, **kw)
            ok, err = False, "NO ERROR RAISED"
        except PackError as ex:
            err = str(ex)
            ok = expected_substr in err
        except Exception as ex:  # noqa: BLE001
            ok, err = False, f"wrong exception {type(ex).__name__}: {ex}"
        results.append(dict(name=name, detected=bool(ok), expected=expected_substr, error=err))

    # positive control on the sample pack
    verify_pack(SAMPLE_PACK, SAMPLE_SLOTS, SAMPLE_ENTRIES, require_contiguous=False, do_random=True)

    # 1 corrupt PCM byte in first clip
    e = [dict(x) for x in src_entries]
    pb = bytearray(src_pack)
    pb[e[0]["offset"] + 20] ^= 0x01
    p, s, en = _write_case("corrupt_pcm", bytes(pb), src_slots, e, patch_header=False)
    expect_fail("corrupt_pcm_first_clip", "PCM sha256 mismatch", p, s, en, do_random=False)

    # 1b corrupt PCM byte in last clip
    pb = bytearray(src_pack)
    pb[e[-1]["offset"] + e[-1]["bytes"] - 1] ^= 0x80
    p, s, en = _write_case("corrupt_last_pcm", bytes(pb), src_slots, e, patch_header=False)
    expect_fail("corrupt_pcm_last_clip", "PCM sha256 mismatch", p, s, en, do_random=False)

    # 2 corrupt padding byte
    pad_off = None
    for x in e:
        pad = (-x["bytes"]) % ALIGN
        if pad > 0:
            pad_off = x["offset"] + x["bytes"]
            break
    assert pad_off is not None
    pb = bytearray(src_pack)
    pb[pad_off] = 0x7F
    p, s, en = _write_case("corrupt_padding", bytes(pb), src_slots, e, patch_header=False)
    expect_fail("corrupt_padding_byte", "non-zero padding", p, s, en, do_random=False)

    # 3 corrupt magic
    pb = bytearray(src_pack)
    pb[0] ^= 0x01
    p, s, en = _write_case("corrupt_magic", bytes(pb), src_slots, e, patch_header=False)
    expect_fail("corrupt_header_magic", "bad magic", p, s, en, do_random=False)

    # 4 size field wrong
    pb = bytearray(src_pack)
    pb[16:20] = struct.pack("<I", int.from_bytes(pb[16:20], "little") + 512)
    p, s, en = _write_case("corrupt_header_size", bytes(pb), src_slots, e, patch_header=False)
    expect_fail("corrupt_header_size", "header size", p, s, en, do_random=False)

    # 5 header sha of slots wrong
    pb = bytearray(src_pack)
    pb[25] ^= 0x01
    p, s, en = _write_case("corrupt_slots_hash", bytes(pb), src_slots, e, patch_header=False)
    expect_fail("corrupt_header_slots_hash", "slots.csv sha256 mismatch", p, s, en, do_random=False)

    # 6 header sha of entries wrong
    pb = bytearray(src_pack)
    pb[60] ^= 0x01
    p, s, en = _write_case("corrupt_entries_hash", bytes(pb), src_slots, e, patch_header=False)
    expect_fail("corrupt_header_entries_hash", "entries.json sha256 mismatch", p, s, en, do_random=False)

    # 7 wrong expected magic (087 reader magic on 093 pack)
    p, s, en = _write_case("ok_control", src_pack, src_slots, e, patch_header=False)
    expect_fail("reject_when_expected_magic_is_087", "bad magic", p, s, en,
                expected_magic=b"AI087PCM", do_random=False)

    # 8 missing file
    expect_fail("missing_pack_file", "missing pack file", TMP / "no_such_pack.bin", SAMPLE_SLOTS, SAMPLE_ENTRIES)

    # 9 empty file
    p, s, en = _write_case("empty_file", b"", src_slots, e, patch_header=False)
    expect_fail("empty_pack_file", "empty pack file", p, s, en, do_random=False)

    # 10 missing slot (slots row dropped)
    slots_minus = [dict(x) for x in src_slots[:-1]]
    p, s, en = _write_case("missing_slot", src_pack, slots_minus, e)
    expect_fail("missing_slot_row", "slots rows", p, s, en, do_random=False)

    # 11 truncate by 1 byte (header size not patched -> size mismatch)
    p, s, en = _write_case("truncate_1", src_pack[:-1], src_slots, e, patch_header=False)
    expect_fail("truncate_1_byte", "header size", p, s, en, do_random=False)

    # 12 out-of-bounds: last entry samples enlarged beyond EOF, metadata+header consistent
    e2 = [dict(x) for x in src_entries]
    e2[-1]["samples"] += 100000
    e2[-1]["bytes"] = e2[-1]["samples"] * 2
    s2 = [dict(x) for x in src_slots]
    s2[-1]["samples"] = e2[-1]["samples"]
    p, s, en = _write_case("out_of_bounds", src_pack, s2, e2)
    expect_fail("out_of_bounds_last_clip", "out of bounds", p, s, en, do_random=False)

    # 13 truncated mid last clip with size field patched (bounds error, not size error)
    e3 = [dict(x) for x in src_entries]
    newsize = e3[-1]["offset"] + e3[-1]["bytes"] - 1
    pb = bytearray(src_pack[:newsize])
    p, s, en = _write_case("truncate_mid_last", bytes(pb), src_slots, e3)
    expect_fail("truncate_mid_last_clip", "out of bounds", p, s, en, do_random=False)

    # 14 short-read direct test on read_clip_blockwise with truncated buffer file
    d = TMP / "short_read"
    d.mkdir(parents=True, exist_ok=True)
    short_pack = d / "short.bin"
    short_pack.write_bytes(src_pack[:src_entries[0]["offset"] + 100])
    try:
        with open(short_pack, "rb") as f:
            read_clip_blockwise(f, src_entries[0]["offset"], src_entries[0]["bytes"])
        ok, err = False, "NO ERROR RAISED"
    except PackError as ex:
        ok, err = "short read" in str(ex), str(ex)
    results.append(dict(name="short_read_mid_clip", detected=ok, expected="short read", error=err))

    # 15 ID misalignment: swap ids between entries[0]/entries[1] only (entries hash+header updated)
    e4 = [dict(x) for x in src_entries]
    e4[0]["id"], e4[1]["id"] = e4[1]["id"], e4[0]["id"]
    p, s, en = _write_case("id_misaligned_entries", src_pack, src_slots, e4)
    expect_fail("id_misaligned_entries", "slot/entries mismatch (id)", p, s, en, do_random=False)

    # 16 ID misalignment in slots.csv vs entries (slots id changed, slots hash+header updated)
    s5 = [dict(x) for x in src_slots]
    s5[1]["id"] = s5[0]["id"]
    p, s, en = _write_case("id_misaligned_slots", src_pack, s5, src_entries)
    expect_fail("id_misaligned_slots", "duplicate id/answer_id/sha", p, s, en, do_random=False)

    # 17 answer_id wrong in slots
    s6 = [dict(x) for x in src_slots]
    s6[0]["answer_id"] = "A-Q99999"
    p, s, en = _write_case("answer_id_wrong", src_pack, s6, src_entries)
    expect_fail("answer_id_wrong", "slot/entries mismatch (answer_id)", p, s, en, do_random=False)
    # 18 sha swapped between slots[0]/slots[1] (entries unchanged) -> join mismatch
    s7 = [dict(x) for x in src_slots]
    s7[0]["sha256"], s7[1]["sha256"] = s7[1]["sha256"], s7[0]["sha256"]
    p, s, en = _write_case("sha_swapped_slots", src_pack, s7, src_entries)
    expect_fail("sha_swapped_slots", "slot/entries mismatch (sha256)", p, s, en, do_random=False)

    # 19 slot out of range (slot 0) in entries+slots
    e8 = [dict(x) for x in src_entries]
    s8 = [dict(x) for x in src_slots]
    e8[0]["slot"] = 0
    s8[0]["slot"] = 0
    p, s, en = _write_case("slot_zero", src_pack, s8, e8)
    expect_fail("slot_zero_in_metadata", "slot out of range", p, s, en, do_random=False)

    # 20 duplicate slot / order wrong: swap first two rows of slots and entries
    e9 = [dict(x) for x in src_entries]
    s9 = [dict(x) for x in src_slots]
    for dct in (e9, s9):
        dct[0], dct[1] = dct[1], dct[0]
    p, s, en = _write_case("slot_order_swapped", src_pack, s9, e9)
    expect_fail("slot_order_swapped", "slots not strictly ascending", p, s, en, do_random=False)

    # 21 host lookup bounds: slot 0 / 7001 / -1 / unknown id
    lookup_slot, lookup_id = build_lookup(src_entries)
    for slot in (0, 7001, -1, 99999):
        try:
            lookup_slot(slot)
            ok, err = False, "NO ERROR RAISED"
        except PackError as ex:
            ok, err = "slot out of range" in str(ex), str(ex)
        results.append(dict(name=f"lookup_slot_{slot}", detected=ok, expected="slot out of range", error=err))
    try:
        lookup_id("Q99999")
        ok, err = False, "NO ERROR RAISED"
    except PackError as ex:
        ok, err = "unknown id" in str(ex), str(ex)
    results.append(dict(name="lookup_unknown_id", detected=ok, expected="unknown id", error=err))
    ok = lookup_slot(src_entries[0]["slot"])["id"] == src_entries[0]["id"]
    results.append(dict(name="lookup_valid_slot_ok", detected=ok, expected="valid lookup returns entry", error="" if ok else "lookup failed"))

    # cleanup copies to save space but keep short_read
    for d in TMP.iterdir():
        if d.is_dir() and d.name not in ("short_read",):
            pass  # kept (small, ~1.4MB each); tmp is outside receipt hash scope
    all_ok = all(r["detected"] for r in results)
    return results, all_ok


def main() -> int:
    t0 = time.perf_counter()
    full, _, _, _ = verify_pack(FULL_PACK, FULL_SLOTS, FULL_ENTRIES, require_contiguous=True,
                                do_random=True, do_source_recheck=True)
    sample, _, _, _ = verify_pack(SAMPLE_PACK, SAMPLE_SLOTS, SAMPLE_ENTRIES, require_contiguous=False,
                                  do_random=True, do_source_recheck=True)
    neg, neg_ok = run_negative_tests()
    out = dict(
        role="I", batch="093", tool="verify_pack.py",
        python=sys.version.split()[0], platform=platform.platform(),
        read_block_bytes=BLOCK, rng_seed=RNG_SEED, phase="host_only",
        full=full, sample=sample, negative=neg, negative_all_ok=neg_ok,
        elapsed_s=round(time.perf_counter() - t0, 2),
    )
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("full", "sample", "negative_all_ok", "elapsed_s")}, indent=2)[:3000])
    failed = [r for r in neg if not r["detected"]]
    if failed:
        print("NEGATIVE FAILURES:", json.dumps(failed, ensure_ascii=False), flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
