"""093 I: verify 092 7000-clip audio baseline and emit I/export/slots.csv.

Read-only on 092/087 sources. Only writes inside 093/I/.
Run from anywhere: python -B I/export/build_slots.py
"""
from __future__ import annotations
import csv
import hashlib
import json
import re
import sys
import time
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent          # .../093/I/export
I_ROOT = HERE.parent                             # .../093/I
BATCH = I_ROOT.parent                            # .../093
D0 = BATCH.parent                                # .../真人定向采集
VOICE = D0 / "092" / "voice"
MASTER = D0 / "092" / "content" / "combined.csv"
OUT = HERE / "slots.csv"

EXPECTED_MASTER = "1d7e0085039431d082d477d68aa0b524605e4354b9cc5f72306ba1b44961b206"
EXPECTED_INDEX = "fbbbc2bfd8f70ba5102ead73b7885503a62c426c7ade9103affe991f4bc3ea6b"
EXPECTED_SLOTS = 7000
EXPECTED_PCM_BYTES = 977090658
EXPECTED_SECONDS = 20356.055
FIELDS = ["slot", "id", "answer_id", "sha256", "samples", "wav_rel"]


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def read_csv(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def main() -> int:
    t0 = time.perf_counter()
    stats = json.loads((VOICE / "pack.json").read_bytes())
    master_bytes = MASTER.read_bytes()
    index_bytes = (VOICE / "index.csv").read_bytes()
    assert sha_bytes(master_bytes) == EXPECTED_MASTER == stats["master_sha256"], "092 master mismatch"
    assert sha_bytes(index_bytes) == EXPECTED_INDEX == stats["index_sha256"], "092 index mismatch"

    master = read_csv(MASTER)
    rows = read_csv(VOICE / "index.csv")
    assert len(master) == len(rows) == EXPECTED_SLOTS
    assert stats["verified"] == EXPECTED_SLOTS and stats["deployed"] is False

    out_rows = []
    seen_ids = set()
    seen_sha = set()
    seen_answer_ids = set()
    total_samples = 0
    total_pcm = 0
    min_s = 10**9
    max_s = 0
    for n, (m, r) in enumerate(zip(master, rows, strict=True), 1):
        k = r["id"]
        assert re.fullmatch(r"[A-Za-z0-9_-]+", k), k
        assert m["id"] == k and m["question"] == r["question"] and m["answer"] == r["answer"], k
        assert r["slot"] == str(n), (n, r["slot"])
        assert r["answer_id"] == "A-" + k, k
        assert k not in seen_ids and r["answer_id"] not in seen_answer_ids, k
        seen_ids.add(k)
        seen_answer_ids.add(r["answer_id"])
        samples = int(r["samples"])
        wav_rel = f"listen/{k}.wav"
        wav_path = VOICE / wav_rel
        assert wav_path.is_file(), wav_rel
        with wave.open(str(wav_path), "rb") as w:
            assert w.getnchannels() == 1, k
            assert w.getsampwidth() == 2, k
            assert w.getframerate() == 24000, k
            assert w.getcomptype() == "NONE", k
            assert w.getnframes() == samples, (k, w.getnframes(), samples)
            pcm = w.readframes(samples)
        assert len(pcm) == samples * 2, k
        h = sha_bytes(pcm)
        assert h == r["sha256"], (k, "PCM hash mismatch")
        assert h not in seen_sha, (k, "duplicate PCM")
        seen_sha.add(h)
        total_samples += samples
        total_pcm += len(pcm)
        min_s = min(min_s, samples)
        max_s = max(max_s, samples)
        out_rows.append(dict(slot=n, id=k, answer_id=r["answer_id"], sha256=h, samples=samples, wav_rel=wav_rel))

    assert len(seen_ids) == len(seen_sha) == len(out_rows) == EXPECTED_SLOTS
    assert total_pcm == EXPECTED_PCM_BYTES == stats["pcm_bytes"], total_pcm
    assert abs(total_samples / 24000 - EXPECTED_SECONDS) < 0.0005, total_samples / 24000
    assert min_s == stats["shortest_samples"] and max_s == stats["longest_samples"]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    chunk = []
    header = ",".join(FIELDS) + "\n"
    for row in out_rows:
        chunk.append(",".join(str(row[f]) for f in FIELDS) + "\n")
    OUT.write_bytes((header + "".join(chunk)).encode("utf-8"))
    elapsed = time.perf_counter() - t0
    summary = dict(
        verified=len(out_rows), unique_pcm=len(seen_sha), total_samples=total_samples,
        pcm_bytes=total_pcm, seconds=round(total_samples / 24000, 6),
        shortest_samples=min_s, longest_samples=max_s, longest_bytes=max_s * 2,
        slots_csv_sha256=sha_bytes(OUT.read_bytes()), slots_csv_bytes=OUT.stat().st_size,
        index_sha256=EXPECTED_INDEX, master_sha256=EXPECTED_MASTER, elapsed_s=round(elapsed, 2),
    )
    (I_ROOT / "tmp").mkdir(parents=True, exist_ok=True)
    (I_ROOT / "tmp" / "build_slots_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
