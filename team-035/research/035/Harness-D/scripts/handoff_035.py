#!/usr/bin/env python3
"""Write final READY.json, DONE.json and SHA256SUMS for 035 Harness-D (no model, network or browser)."""
import datetime, hashlib, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out"

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()

def load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))

def write(rel, obj):
    (ROOT / rel).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")

def main():
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    ev = load("out/EVAL_035.json")
    ui = load("out/UI_SMOKE_035.json")
    srv = load("out/SERVER_SMOKE_035.json")
    tr = load("out/TEST_RESULTS_035.json")
    lc = load("out/LIFECYCLE_035.json")
    iv = load("locked/INPUT_VERSIONS.json")
    lock_file = ROOT / "locked/LOCK_MANIFEST.sha256"
    lock_sha = sha(lock_file)
    iq = {x["rel"]: x["sha256"] for x in iv["source_q"]}
    eval_compact = {}
    for method, groups in ev["eval_metrics"].items():
        eval_compact[method] = {g: {k: v[k] for k in ["total", "proposed", "correct_proposals", "wrong_proposals", "abstain", "strict_qid_correct"]} for g in ["target", "user_orig", "user_para", "public100", "oos50", "all"] for k, v in [(g, groups[g])]}

    unresolved = [
        {"id": "GAP-HD035-PC-STRONG-MODEL-NOT-BOARD", "reason_zh": "CPU Whisper 是电脑强模型演示，不是 S3 端侧效果或新模型验收。"},
        {"id": "GAP-HD035-NO-NEW-ASR-INFERENCE", "reason_zh": "1014 行离线指标是对 033 预生成转写的确定性重算，不是本模型新 ASR 准确率；12 条本机重转写仅接线冒烟。"},
        {"id": "GAP-HD035-REAL-MICROPHONE-UNOPENED", "reason_zh": "真实麦克风/声卡采集未做也未打开，仅以 getUserMedia 拒绝桩验证显式点击调用与状态不变。"},
        {"id": "GAP-HD035-DEFAULT-BROWSER-OPEN-UNEXERCISED", "reason_zh": "一键脚本均以 --no-open 实测；默认自动弹系统浏览器路径未实点。"},
        {"id": "GAP-HD035-ONSET-TIMING-UNMEASURED", "reason_zh": "首个确认音节、最终回答首个音节未测；点击/状态/预生成 elapsed 都不是声学首音节时延。"},
        {"id": "GAP-HD035-KEYWORD-RECALL-FALSE-POSITIVES", "reason_zh": "关键词召回在1014行有19个错误建议；仅独立可见建议，不接自动路由。"},
        {"id": "GAP-HD035-GUARD-HEURISTIC-NOT-CALIBRATED", "reason_zh": "0.17、否定存在性、情绪极性、问题类型、主题线索是词法启发式，不是校准概率，不外推到其它口音/噪声/新模型/儿童语音。"}
    ]

    ready = {
        "schema": "aitoy.035.harness_d.ready.v1",
        "owner": "Harness-D",
        "task_id": "035",
        "status": "completed_pending_review",
        "ready_for_review": True,
        "signable": False,
        "accepted": False,
        "frozen_local_utc": now,
        "scope": "035 Harness-D offline PC strong-model replay page and deterministic 1014-row text evaluation; not board acceptance, not user approval",
        "verification_receipt_expected": "out/VERIFY_035.json (dynamic; excluded from SHA256SUMS to avoid self-reference)",
        "note_zh": "已交付待用户/总控复核；未训练、未调参、未上传、未接板卡、未改现役、未开真实麦克风。"
    }
    write("READY.json", ready)

    # Freeze the final file set before computing its manifest. VERIFY is produced after and excluded.
    excluded = {"SHA256SUMS", "out/VERIFY_035.json"}
    files = sorted([p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*") if p.is_file() and p.relative_to(ROOT).as_posix() not in excluded])
    if "DONE.json" not in files:
        files = sorted(files + ["DONE.json"])

    done = {
        "schema": "aitoy.035.harness_d.done.v1",
        "owner": "Harness-D",
        "task_id": "035",
        "task_name": "原字符/近音增强影子切换的电脑强模型离线回放",
        "status": "completed_pending_review",
        "signable": False,
        "accepted": False,
        "ready_for_review": True,
        "generated_local_utc": now,
        "scope": "PC-only strong-model Whisper demonstration on frozen transcripts across the original 1000-question library; no board or live-model acceptance claimed.",
        "review_note_zh": "仅提交用户/总控复核；本批的模拟点击、离线重算、拒识桩、故障注入均不是真人成功或验收批准。",
        "deliverable_paths": {"report": "REPORT.md", "readme": "README.md", "repro_commands": "REPRO_COMMANDS.md", "ready": "READY.json", "checksums": "SHA256SUMS", "web_entry": "web/index.html", "one_click_start": "START_035.cmd", "one_click_stop": "STOP_035.cmd", "verify_script": "scripts/verify_035.py", "verify_receipt": "out/VERIFY_035.json"},
        "counts": {
            "questions": 1000, "official_answers": 61, "samples_precomputed": 12, "cache_wav_files": 61, "sample_wav_files": 12,
            "eval_rows": ev["row_count"], "eval_exact_rows": 1000, "phonetic_records": len(load("data/review_bundle_035.json")["phonetic_records"]), "keyword_rules": 40,
            "unit_tests": tr["tests"], "unit_tests_passed": tr["passed"], "ui_checks": ui["checks_total"], "ui_checks_passed": ui["checks_passed"], "server_checks": srv["checks_total"], "server_checks_passed": srv["checks_passed"], "server_whisper_replays": srv["replay_count"], "screenshots": len(ui["screenshots"]), "checksum_files": len(files)
        },
        "evaluation": {"scope_note_zh": "历史预生成转写的离线确定性文本重算；正确提议须同官方意图/答案；abstain 即澄清/重说不提议；strict_qid_correct为精确qid辅助列。未重新运行ASR，不是新模型验收。", "methods": eval_compact, "official_exact_1000_char": ev["official_exact_1000_char"], "guard_blocked_raw_q_gate_proposals": ev["guard_blocked_raw_q_gate_proposals"]},
        "input_sha256": {
            "task": iq["035_任务单.md"], "acceptance": iq["验收.md"], "official_1000_csv": iv["official_csv"]["sha256"], "phonetic_whisper_csv": iq["phonetic_whisper.csv"], "persistent_gate_py_q": iq["gate.py"], "paired_csv": iq["paired.csv"], "replay20_csv": iq["replay20.csv"], "items214_ref": iv["items214_ref"]["sha256"], "scores_214_034": iv["scores_214_034"]["sha256"], "whisper_blind_800": iv["whisper_blind_800"]["sha256"], "textprobe_033": iv["textprobe_033"]["sha256"], "design_lock": sha(ROOT / "locked/DESIGN_035.json"), "keyword_rules": iv["keyword_rules"]["sha256"], "lock_manifest": lock_sha, "whisper_model_bin": next(x["sha256"] for x in iv["whisper_model_files"] if x["path"].endswith("model.bin")), "base_034_bundle_optional": ev["hashes"].get("base_034_bundle_sha256", "recorded_in_bundle_provenance")
        },
        "artifact_sha256": {r: sha(ROOT / r) for r in ["REPORT.md", "README.md", "REPRO_COMMANDS.md", "web/core.js", "web/app.js", "web/index.html", "web/style.css", "web/data.js", "data/review_bundle_035.json", "out/EVAL_035.json", "out/EVAL_035_ROWS.jsonl", "out/EVAL_035_EXACT1000.jsonl", "out/UI_SMOKE_035.json", "out/SERVER_SMOKE_035.json", "out/TEST_RESULTS_035.json", "scripts/verify_035.py"]},
        "tests_and_evidence": {"unit_tests": "out/TEST_RESULTS_035.json", "unit_tap": "out/CORE_TESTS_035.tap", "server_smoke": "out/SERVER_SMOKE_035.json", "ui_smoke": "out/UI_SMOKE_035.json", "ui_download": "out/UI_SMOKE_035_downloaded_events.jsonl", "lifecycle": "out/LIFECYCLE_035.json", "lifecycle_raw": "out/LIFECYCLE_RAW_035.json", "lifecycle_wrapper": "out/LIFECYCLE_WRAPPER_035.json", "eval_json": "out/EVAL_035.json", "eval_rows": "out/EVAL_035_ROWS.jsonl", "eval_exact": "out/EVAL_035_EXACT1000.jsonl", "note_zh": "环境可无头Chrome/CDP、本机Whisper服务仅绑定127.0.0.1；无真实麦克风打开、无云端/板卡。控制台仅1条已说明的故障注入噪声，unexpected为0。"},
        "amendments": [{"id": "AMEND-HD035-001-SOURCE-TEXTPROBE-LOCK", "file": "locked/AMENDMENT_001_SOURCE_LOCK.json", "sha256": sha(ROOT / "locked/AMENDMENT_001_SOURCE_LOCK.json"), "summary_zh": "初锁漏复制实际算法源033/textprobe.py；在开发探针后、最终eval前补锁并记录；未改算法、规则、阈值或结果。"}],
        "unresolved_ids": [x["id"] for x in unresolved],
        "unresolved": unresolved,
        "boundaries": {"original_1000_only": True, "s05_read": False, "old_sealed_test_read": False, "new_training_or_tuning": False, "int4": False, "open_direct_answer": False, "cloud_upload": False, "board_or_serial": False, "new_human_data_collected": False, "real_microphone_opened": False, "automatic_playback": False, "raw_audio_saved_by_page": False, "live_code_changed": False, "034_page_touched": False, "existing_034_listener_after_tests": "127.0.0.1:18734 PID 31880 still listening (observed); not modified", "all_ui_events_simulated_or_fixture": True, "file_writes_only_in_role_dir": True},
        "checksum": {"file": "SHA256SUMS", "algorithm": "sha256", "covers_checksum_files": len(files), "excludes": ["SHA256SUMS", "out/VERIFY_035.json"], "format": "hex sha256 + two spaces + posix relative path; LF; sorted"},
        "reproduce_note_zh": "只读独立验证见 REPRO_COMMANDS.md 的 verify_035.py --require-sums；不要在终态原目录重跑构建/冒烟脚本以免覆写哈希。"
    }
    write("DONE.json", done)

    lines = []
    for rel in files:
        lines.append(sha(ROOT / rel) + "  " + rel)
    (ROOT / "SHA256SUMS").write_text(chr(10).join(lines) + chr(10), encoding="utf-8", newline="")
    print("AITOY035_HANDOFF_WRITTEN " + json.dumps({"done_sha256": sha(ROOT / "DONE.json"), "ready_sha256": sha(ROOT / "READY.json"), "sha256sums_sha256": sha(ROOT / "SHA256SUMS"), "checksum_file_count": len(files)}, ensure_ascii=False))

if __name__ == "__main__":
    main()
