"""093 I: exact byte-size accounting and parametric transfer-time estimates (offline, no I/O to devices).

Full pack / 10-slot sample pack sizes are exact from the built files; transfer times are estimates
that exclude framing protocols, per-block ACK, file-system and mount overhead.
"""
from __future__ import annotations
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENTRIES = HERE / "entries.json"
OUT = HERE / "capacity.json"
SERIAL_BAUD = 2_000_000
SERIAL_BITS_PER_BYTE = 10  # 8N1 assumption: 1 start + 8 data + 1 stop
RATES_MBPS = [1, 2, 5, 10, 20, 30]  # decimal MB/s = 1,000,000 bytes/s
OLD_BOARD_VERIFY_S = 38.031  # 087.4 measured whole-pack readback/verification time (seconds)
OLD_BOARD_BYTES = 77_886_464


def subset_bytes(entries, slots):
    slot_set = set(slots)
    chosen = [e for e in entries if e["slot"] in slot_set]
    if len(chosen) != len(slot_set):
        raise SystemExit("unknown slots requested")
    size = 512
    payload = 0
    for e in chosen:
        payload += e["bytes"]
        size += ((e["bytes"] + 511) // 512) * 512
    return dict(slots=len(chosen), bytes=size, payload_bytes=payload,
                padding_bytes=size - 512 - payload, max_clip_bytes=max(e["bytes"] for e in chosen))


def main():
    entries = json.loads(ENTRIES.read_text(encoding="utf-8"))
    full_bytes = (HERE / "A093.BIN").stat().st_size
    sample_bytes = (HERE / "A093_SAMPLE.BIN").stat().st_size
    if len(sys.argv) >= 3 and sys.argv[1] == "--slots":
        slots = [int(x) for x in sys.argv[2].split(",") if x.strip()]
        print(json.dumps(subset_bytes(entries, slots), indent=2))
        return

    payload_full = sum(e["bytes"] for e in entries)
    assert full_bytes == 512 + sum(((e["bytes"] + 511) // 512) * 512 for e in entries)
    sample_entries = json.loads((HERE / "sample_entries.json").read_text(encoding="utf-8"))
    payload_sample = sum(e["bytes"] for e in sample_entries)
    assert sample_bytes == 512 + sum(((e["bytes"] + 511) // 512) * 512 for e in sample_entries)

    def block(b):
        return dict(bytes=b, MB_decimal=round(b / 1e6, 3), MiB_binary=round(b / 1048576, 3),
                    blocks_512=b // 512, blocks_8192=math.ceil(b / 8192))

    serial_rate = SERIAL_BAUD / SERIAL_BITS_PER_BYTE  # bytes/s upper bound on payload throughput
    entries_rates = []
    for r in RATES_MBPS:
        bps = r * 1_000_000
        entries_rates.append(dict(rate_MBps=r, full_s=round(full_bytes / bps, 2),
                                  full_min=round(full_bytes / bps / 60, 2),
                                  sample_s=round(sample_bytes / bps, 3)))
    board_rate = OLD_BOARD_BYTES / OLD_BOARD_VERIFY_S  # bytes/s from 087 measurement
    out = dict(
        formula="pack_bytes = 512 (header) + sum_i ceil(samples_i*2 / 512) * 512",
        full=dict(file="A093.BIN", slots=len(entries), **block(full_bytes), payload_bytes=payload_full,
                  padding_bytes=full_bytes - 512 - payload_full,
                  max_clip_bytes=max(e["bytes"] for e in entries),
                  max_clip_memory_bound="read whole clip into RAM: max 253,074 bytes + 8 KiB block buffer (as in old blockRead87)"),
        sample=dict(file="A093_SAMPLE.BIN", slots=len(sample_entries), **block(sample_bytes),
                    payload_bytes=payload_sample, padding_bytes=sample_bytes - 512 - payload_sample,
                    max_clip_bytes=max(e["bytes"] for e in sample_entries),
                    slots_list=[e["slot"] for e in sample_entries]),
        transfer_estimates=dict(
            notice="Estimates only. Not measured on hardware; no protocol/framing/ACK/file-system/mount overhead included.",
            serial_CH340_2000000baud_8N1=dict(
                assumption="10 bits per byte (8N1), no block headers/ACK/retries",
                max_payload_bytes_per_s=serial_rate,
                full_s=round(full_bytes / serial_rate, 2), full_min=round(full_bytes / serial_rate / 60, 2),
                sample_s=round(sample_bytes / serial_rate, 3),
            ),
            card_reader_rates=entries_rates,
            linear_from_087_board_verify=dict(
                basis="087.4 measured 38.031 s whole-pack 8 KiB block read+verify of 77,886,464 bytes; linear byte scaling only, not a 093 board measurement",
                derived_bytes_per_s=round(board_rate, 1),
                full_s_linear=round(full_bytes / board_rate, 1),
                full_min_linear=round(full_bytes / board_rate / 60, 1),
            ),
        ),
    )
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
