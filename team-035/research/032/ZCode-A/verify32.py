"""032 ZCode-A · independent verification of deliverables."""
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
    cfg = J("CONFIG_032.json")
    for k, v in cfg["inputs"].items():
        p = D / k
        if not p.exists() or sha_file(p) != v["sha256"]:
            problems.append({"issue": "input_hash", "path": k})
    for name, v in cfg.get("q_hash_check", {}).items():
        p = D / "031_总控验收" / name
        if not p.exists() or sha_file(p) != v["listed"]:
            problems.append({"issue": "q_hash", "name": name})
    nt = J("NO_TAIL_AUDIT_032.json")
    if not nt.get("all_ok") or nt.get("rows") != 2945 or nt.get("unique_voices") != 24:
        problems.append({"issue": "no_tail_audit"})
    ar = J("AUDIT32_RUNS.json")
    if not ar.get("all_ok"):
        problems.append({"issue": "audit_runs", "n_problems": len(ar.get("problems", []))})
    if len(ar.get("runs", {})) != 8:
        problems.append({"issue": "audit_run_count"})
    for rid, r in ar.get("runs", {}).items():
        if not r.get("ok"):
            problems.append({"issue": "run_not_ok", "run": rid})
        for step in ("100", "200", "400"):
            if not (HERE / "runs" / f"{rid}_s{step}.pt").exists():
                problems.append({"issue": "missing_ckpt", "run": rid, "step": step})
    u = J("UNIFIED032.json")
    if not u.get("all_ok") or u.get("q_pairs_rows") != 1656 or u.get("unified_rows") != 1656 \
       or u.get("q_pairs_mismatches") != 0:
        problems.append({"issue": "unified032", "all_ok": u.get("all_ok"),
                         "rows": u.get("unified_rows"), "qm": u.get("q_pairs_mismatches")})
    for arm in ("A", "B", "C", "D"):
        m = u.get("totals_target", {}).get(arm)
        if not m or m.get("n") != 800:
            problems.append({"issue": "totals_target", "arm": arm})
        if arm not in u.get("strata_target", {}).get("all_target", {}).get("arms", {}):
            problems.append({"issue": "strata_target", "arm": arm})
    for s in ("user_orig", "user_para", "oos50", "public100"):
        if s not in u.get("strata_regression", {}):
            problems.append({"issue": "strata_regression_missing", "set": s})
    for c in ("q_pairs_mismatches", "transitions", "folds"):
        if c not in u:
            problems.append({"issue": "unified_field_missing", "field": c})
    sel = J("SELECTION032.json")
    if not sel.get("all_ok"):
        problems.append({"issue": "selection032"})
    for mn in ("A_s400", "B_s400", "C_s100", "C_s200", "C_s400", "D_s100", "D_s200", "D_s400"):
        if mn not in sel.get("models", {}) or sel["models"][mn]["aggregate_4fold"]["n"] != 800:
            problems.append({"issue": "selection_model", "model": mn})
    lp = J("LOGP_INTERFACE_TEST_032.json")
    if not lp.get("all_ok"):
        problems.append({"issue": "logp_test"})
    if not (HERE / "REPORT.md").exists():
        problems.append({"issue": "report_missing"})
    else:
        txt = (HERE / "REPORT.md").read_text(encoding="utf-8")
        for sec in ("统一 K32 结果", "D 上限", "logp 本机回放接口", "未做与缺口"):
            if sec not in txt:
                problems.append({"issue": "report_section_missing", "section": sec})
    # check 32 scheduled C real old/new/pair not changed and D cap
    for rid, r in ar.get("runs", {}).items():
        if rid.startswith("D_") and r.get("cap", {}).get("colleague_max_uses_13slots", 99) > 8:
            problems.append({"issue": "cap_violation", "run": rid})
        if rid.startswith("C_") and r.get("real_mismatch") != 0:
            problems.append({"issue": "c_real_mismatch", "run": rid})
    out = {"task": "032 ZCode-A", "kind": "verify32", "problems": problems, "all_ok": not problems}
    (HERE / "VERIFY_032.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "n_problems": len(problems),
                      "problems": problems[:10]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
