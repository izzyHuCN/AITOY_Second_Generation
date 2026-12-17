"""034 ZCode-A · independent verification of deliverables."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]


def sha_file(p):
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def J(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def main():
    problems = []
    cfg = J("CONFIG_034.json")
    for k, v in cfg["inputs"].items():
        p = D / k
        if not p.exists() or sha_file(p) != v["sha256"]:
            problems.append({"issue": "input_hash", "path": k})
    for name, v in cfg.get("q_hash_check", {}).items():
        p = D / "033_总控验收" / name
        if not p.exists() or sha_file(p) != v["listed"]:
            problems.append({"issue": "q_hash", "name": name})
    fa = J("F5000_AUDIT_034.json")
    if not fa.get("all_ok") or not fa["checks"].get("q_gpu_replay_target4_expected_471"):
        problems.append({"issue": "f5000_audit"})
    rep = J("REPLAY_F5000_034.json")
    if not rep.get("all_ok") or rep.get("q_mismatches") != 0 or rep.get("target4_hit") != 471 or rep.get("rows") != 1014:
        problems.append({"issue": "f5000_replay", "q_mismatches": rep.get("q_mismatches"),
                         "target4_hit": rep.get("target4_hit"), "rows": rep.get("rows")})
    la = J("TEST_LENGTH_AWARE_034.json")
    if not la.get("all_ok") or not all(la["code_checks"][k] for k in
                                       ("model2_uses_pack_padded_sequence", "model2_masks_conv_padding",
                                        "train32_passes_lengths", "train34_uses_common_combined_loss_with_lengths")):
        problems.append({"issue": "length_aware_test"})
    aud = J("AUDIT34_RUNS.json")
    if not aud.get("all_ok") or aud.get("training_order_actual") != ["S02", "S04", "S01", "S03"]:
        problems.append({"issue": "audit34_runs", "n": len(aud.get("problems", [])),
                         "order": aud.get("training_order_actual")})
    for sp in ("S01", "S02", "S03", "S04"):
        rid = f"F5_{sp}_1401"
        r = aud.get("runs", {}).get(rid)
        if not r or not r.get("ok"):
            problems.append({"issue": "run_not_ok", "run": rid})
        for step in (50, 100, 200, 400):
            if not (HERE / "runs" / f"{rid}_s{step}.pt").exists():
                problems.append({"issue": "missing_ckpt", "run": rid, "step": step})
        if r and (r.get("trainable_items_total", 0) + r.get("skipped_items_total", 0) != 8400):
            problems.append({"issue": "trainable_slots", "run": rid})
    ev = J("EVAL34.json")
    if not ev.get("all_ok") or ev.get("rows") != 9936 or ev.get("three_way_asserts", {}).get("mismatches") != 0:
        problems.append({"issue": "eval34", "rows": ev.get("rows"), "three_way": ev.get("three_way_asserts")})
    for key in ("C032_s400", "F5000_raw_s0", "F5adapt_s50", "F5adapt_s100", "F5adapt_s200", "F5adapt_s400"):
        r = ev.get("results", {}).get(key)
        if not r or r["metrics"]["target_all"]["n"] != 800 or r["metrics"]["regression_all"]["n"] != 856:
            problems.append({"issue": "eval34_result", "key": key})
        for sp in ("S01", "S02", "S03", "S04"):
            if r and (r["per_fold"][sp]["target"]["n"] != 200 or r["per_fold"][sp]["regression"]["n"] != 214):
                problems.append({"issue": "eval34_per_fold", "key": key, "fold": sp})
    for key in ("C032_s400__to__F5000_raw_s0", "F5000_raw_s0__to__F5adapt_s400",
                "C032_s400__to__F5adapt_s400"):
        if key not in ev.get("paired", {}):
            problems.append({"issue": "eval34_paired_missing", "key": key})
        else:
            t = ev["paired"][key]
            if t.get("all_target", {}).get("n") != 800 or t.get("regression_all", {}).get("n") != 856:
                problems.append({"issue": "eval34_paired_n", "key": key,
                                 "target": t.get("all_target", {}).get("n"),
                                 "reg": t.get("regression_all", {}).get("n")})
    if "single_vs_perfold_weights" not in ev:
        problems.append({"issue": "eval34_single_perfold_missing"})
    if not (HERE / "REPORT.md").exists():
        problems.append({"issue": "report_missing"})
    else:
        txt = (HERE / "REPORT.md").read_text(encoding="utf-8")
        for sec in ("F5000 严格核对与 Q/gpu_replay 复现", "长度感知", "统一 K32 四折结果", "单一权重与分折权重", "未做与缺口"):
            if sec not in txt:
                problems.append({"issue": "report_section_missing", "section": sec})
    out = {"task": "034 ZCode-A", "kind": "verify34", "problems": problems, "all_ok": not problems}
    (HERE / "VERIFY_034.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "n_problems": len(problems),
                      "problems": problems[:10]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
