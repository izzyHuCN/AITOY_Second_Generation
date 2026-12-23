"""093 I: compose I/export/manifest.json from the built artifacts (hashes everything except itself)."""
from __future__ import annotations
import datetime
import hashlib
import json
import platform
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
I_ROOT = HERE.parent
BATCH = I_ROOT.parent
D0 = BATCH.parent
OUT = HERE / "manifest.json"
FIXED_MASTER = "1d7e0085039431d082d477d68aa0b524605e4354b9cc5f72306ba1b44961b206"
FIXED_INDEX = "fbbbc2bfd8f70ba5102ead73b7885503a62c426c7ade9103affe991f4bc3ea6b"
EXPECTED_087_SHA = "cb381fd170ac649537e4596f52f901e414b07e82c004d3f596377a95aa0e3c26"


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def file_info(path: Path):
    return dict(path=path.relative_to(HERE).as_posix(), bytes=path.stat().st_size, sha256=sha_file(path))


def input_info(rel: str, expect_sha: str | None = None):
    p = D0 / rel
    info = dict(path=str(p).replace("\\", "/"), bytes=p.stat().st_size, sha256=sha_file(p),
                mtime_ns=p.stat().st_mtime_ns)
    if expect_sha is not None:
        info["expected_sha256"] = expect_sha
        info["matches_expected"] = info["sha256"] == expect_sha
        assert info["matches_expected"], (rel, info["sha256"])
    return info


def main():
    slots_rows = (HERE / "slots.csv").read_text(encoding="utf-8").splitlines()
    assert slots_rows[0] == "slot,id,answer_id,sha256,samples,wav_rel"
    assert len(slots_rows) == 7001
    entries = json.loads((HERE / "entries.json").read_text(encoding="utf-8"))
    sample_entries = json.loads((HERE / "sample_entries.json").read_text(encoding="utf-8"))
    verification = json.loads((HERE / "verification.json").read_text(encoding="utf-8"))
    capacity = json.loads((HERE / "capacity.json").read_text(encoding="utf-8"))
    cross = json.loads((HERE / "b_crosscheck.json").read_text(encoding="utf-8"))
    pack = json.loads((I_ROOT / "tmp" / "pack_summary.json").read_text(encoding="utf-8"))
    build = json.loads((I_ROOT / "tmp" / "build_slots_summary.json").read_text(encoding="utf-8"))

    # header hex of full pack (first 84 bytes) for readers
    with open(HERE / "A093.BIN", "rb") as f:
        header = f.read(512)
    assert header[:8] == b"AI093PCM"
    assert all(b == 0 for b in header[84:])

    inputs = [
        input_info("092/content/combined.csv", FIXED_MASTER),
        input_info("092/voice/index.csv", FIXED_INDEX),
        input_info("092/voice/pack.json"),
        input_info("092/voice/说明.md"),
        input_info("092/voice/verify92.py"),
        input_info("092/board/fw/main/card87.inc"),
        input_info("087/voice/pack.json"),
        input_info("087/voice/pack.py"),
        input_info("087/voice/A087.BIN", EXPECTED_087_SHA),
    ]
    old_pack = json.loads((D0 / "087" / "voice" / "pack.json").read_text(encoding="utf-8"))
    assert old_pack["sha256"] == EXPECTED_087_SHA and old_pack["slots"] == 445

    artifacts = {}
    for p in sorted(HERE.rglob("*")):
        if p.is_file() and p.name != "manifest.json":
            artifacts[p.relative_to(HERE).as_posix()] = file_info(p)

    full = pack["full"]
    sample = pack["sample"]
    manifest = dict(
        batch="093", role="I", phase="host_only", generated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        generator=dict(script="manifest.py", python=sys.version.split()[0], python_executable=sys.executable,
                       platform=platform.platform()),
        summary=dict(
            mapping_rows=7000, unique_pcm=7000, pcm_bytes=977090658, total_samples=488545329,
            seconds=20356.055375, shortest_samples=26206, longest_samples=126537,
            resample="none: 092/voice WAV PCM16 is copied byte-for-byte; no WAV header in pack; source sha == pack sha, samples unchanged",
            pack="A093.BIN", old_pack="087/voice/A087.BIN (445 slots, read-only, unchanged)",
            b_crosscheck=cross["status"], hardware_touched=False, deployed=False,
        ),
        baseline_inputs=inputs,
        mapping=dict(
            file=file_info(HERE / "slots.csv"),
            columns=["slot", "id", "answer_id", "sha256", "samples", "wav_rel"],
            wav_rel_base="092/voice", sha256_scope="raw PCM bytes (samples*2, excludes WAV header)",
            row_count=7000, exact_summary=build,
        ),
        pack_format=dict(
            doc="FORMAT.md", magic="AI093PCM", header_bytes=512, alignment_bytes=512,
            sample_rate_hz=24000, channels=1, bit_depth=16, byte_order="little-endian signed (int16 LE)",
            pcm_only_no_wav_header=True, offset_type="uint32 LE (512-aligned, >=512)",
            max_supported_file_bytes=0xFFFFFFFF,
            header_layout=dict(
                bytes_0_7="magic ASCII AI093PCM",
                bytes_8_11="slot_count uint32 LE = 7000 (sample pack: 10)",
                bytes_12_15="sample_rate uint32 LE = 24000",
                bytes_16_19="file_size bytes uint32 LE",
                bytes_20_51="sha256(slots.csv raw bytes) 32 bytes",
                bytes_52_83="sha256(entries.json raw bytes) 32 bytes",
                bytes_84_511="zero padding",
            ),
            entries_fields=["slot", "id", "answer_id", "offset", "samples", "bytes", "peak", "sha256"],
            checksum_boundary="per-clip sha256 = SHA-256(PCM bytes [offset, offset+samples*2)); excludes 512B header, WAV header and 512B padding",
            header_sha256=full["header_sha256"],
            header_prefix84_hex=header[:84].hex(),
        ),
        full_pack=dict(
            **file_info(HERE / "A093.BIN"), format_magic="AI093PCM", slots=7000,
            header_sha256=full["header_sha256"], payload_bytes=full["payload_bytes"],
            padding_bytes=full["padding_bytes"], max_clip_bytes=full["max_clip_bytes"],
            entries_json=file_info(HERE / "entries.json"), entries_csv=file_info(HERE / "entries.csv"),
        ),
        sample_pack=dict(
            **file_info(HERE / "A093_SAMPLE.BIN"), format_magic="AI093PCM", slots=sample["slots"],
            header_sha256=sample["header_sha256"], payload_bytes=sample["payload_bytes"],
            padding_bytes=sample["padding_bytes"], max_clip_bytes=sample["max_clip_bytes"],
            original_slots=sample["sample_slots"], purpose="10-clip subset pack for host format/negative tests and byte-exact small-pack estimate; not a deployable business pack",
            slots_csv=file_info(HERE / "sample_slots.csv"),
            entries_json=file_info(HERE / "sample_entries.json"), entries_csv=file_info(HERE / "sample_entries.csv"),
        ),
        verification=dict(
            file=file_info(HERE / "verification.json"),
            host_only=True, read_block_bytes=verification["read_block_bytes"], rng_seed=verification["rng_seed"],
            full=dict(sequential_chunks=verification["full"]["sequential_chunks"],
                      random_order_slots=verification["full"]["random_order_slots"],
                      random_chunks=verification["full"]["random_chunks"],
                      cross_8k_clips=verification["full"]["cross_8k_clips"],
                      first_slot=verification["full"]["first_slot"], last_slot=verification["full"]["last_slot"],
                      source_recheck_slots=[x["slot"] for x in verification["full"]["source_recheck"]],
                      elapsed_s=verification["full"]["elapsed_s"]),
            sample=dict(sequential_chunks=verification["sample"]["sequential_chunks"],
                        random_order_slots=verification["sample"]["random_order_slots"],
                        cross_8k_clips=verification["sample"]["cross_8k_clips"]),
            negative_total=len(verification["negative"]), negative_all_ok=verification["negative_all_ok"],
        ),
        capacity=dict(file=file_info(HERE / "capacity.json"), summary=capacity["full"],
                      sample=capacity["sample"], transfer_estimates=capacity["transfer_estimates"]),
        b_crosscheck=dict(file=file_info(HERE / "b_crosscheck.json"), status=cross["status"],
                          mismatch_csv=file_info(HERE / "b_mismatch.csv")),
        artifacts=artifacts,
        reproduce=dict(
            note="在 D0（真人定向采集）下用本机 Python 3.12 执行；先跑 build_slots 再 pack93 再 verify_pack 再 estimate/crosscheck/manifest。不要运行旧批刷机/串口/云脚本。",
            python_executable=sys.executable,
            commands=[
                f'& "{sys.executable}" -B 093/I/export/build_slots.py',
                f'& "{sys.executable}" -B 093/I/export/pack93.py',
                f'& "{sys.executable}" -B 093/I/export/verify_pack.py',
                f'& "{sys.executable}" -B 093/I/export/estimate.py',
                f'& "{sys.executable}" -B 093/I/export/crosscheck_b.py',
                f'& "{sys.executable}" -B 093/I/export/manifest.py',
            ],
        ),
        limitations=[
            "仅主机离线：未接触串口、TF 卡、实板、烧录、录音或外放；A093.BIN 只是 I/export 下的候选包。",
            "未做逐条人工听审、适龄审核或体验验收。",
            "B 的 slots.csv 尚未交付，交叉核对状态为 pending；C 可在 B 到齐后运行 crosscheck_b.py 复核。",
            "传输时间为估算（整包/小样本包字节数精确），非实测；未测实卡带宽、冷启动打开耗时或板端播放。",
            "A093.BIN 未在板上读取；旧固件按 A087.BIN/cache87.h 读取 445 槽，不能直接读本包，需 C 按 FORMAT.md 接入。",
        ],
    )
    OUT.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("manifest written:", OUT.name, OUT.stat().st_size, "bytes; artifacts:", len(artifacts))
    print("A093.BIN sha256:", full["sha256"], "bytes:", full["bytes"])
    print("A093_SAMPLE.BIN sha256:", sample["sha256"], "bytes:", sample["bytes"])


if __name__ == "__main__":
    main()
