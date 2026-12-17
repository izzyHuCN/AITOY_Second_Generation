"""030 ZCode-A · independent verification of deliverables."""
import argparse
import csv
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


def jl(p):
    with Path(p).open(encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--completed-folds", default="S01_1401,S02_1401,S03_1401,S04_1402")
    args = ap.parse_args()
    problems = []
    cfg = json.loads((HERE / "CONFIG_030.json").read_text(encoding="utf-8"))
    for k, v in cfg["inputs"].items():
        p = D / k
        if not p.exists() or sha_file(p) != v["sha256"]:
            problems.append({"issue": "input_hash", "path": k})
    # Q hashes
    qmap = {}
    for line in (D / "029_总控验收" / "SHA256.txt").read_text(encoding="utf-8-sig").splitlines():
        parts = line.split()
        if len(parts) >= 2 and len(parts[0]) == 64:
            qmap[parts[-1]] = parts[0].lower()
    for name in ("030_任务单.md", "验收.md", "public_smoke.py", "public_intersection_local_review.csv", "excluded.csv"):
        if sha_file(D / "029_总控验收" / name) != qmap.get(name):
            problems.append({"issue": "q_hash", "name": name})
    # selection fold arms
    for arm in ("A", "B", "C"):
        rid = f"{arm}_S02_1401"
        p = HERE / f"TRAIN30_{rid}.json"
        if not p.exists():
            problems.append({"issue": "missing_train_summary", "run": rid})
            continue
        s = json.loads(p.read_text(encoding="utf-8"))
        log = HERE / "logs" / f"{rid}.jsonl"
        st = [r for r in jl(log) if r.get("event") == "step"]
        if len(st) != 400 or st[-1]["weight_sha256"] != s["weight_sha256_final"]:
            problems.append({"issue": "train_log", "run": rid, "steps": len(st)})
        ck = HERE / "runs" / f"{rid}_s400.pt"
        if not ck.exists():
            problems.append({"issue": "missing_export", "run": rid})
        import torch
        c = torch.load(str(ck), map_location="cpu", weights_only=True)
        if c.get("params") != 109629 or c.get("weight_sha256") != s["weight_sha256_final"]:
            problems.append({"issue": "export_weight", "run": rid})
        if arm == "C":
            if "intent_head" in c or any("head" in k for k in c.get("model", {})):
                problems.append({"issue": "C_head_not_removed"})
        for setname in ("dev98", "S02", "regression"):
            if not (HERE / f"EVAL30_{rid}_{setname}.json").exists():
                problems.append({"issue": "missing_eval", "run": rid, "set": setname})
    audit = json.loads((HERE / "AUDIT30_SELECTION.json").read_text(encoding="utf-8"))
    if not audit.get("all_ok"):
        problems.append({"issue": "audit_selection_not_ok", "detail": audit.get("problems")[:2]})
    if audit.get("reproduction", {}).get("A_vs_frozen_steps_mismatch") != 0:
        problems.append({"issue": "A_repro_steps"})
    sel = json.loads((HERE / "SELECTION_030.json").read_text(encoding="utf-8"))
    if sel.get("selected") != "B":
        problems.append({"issue": "selection_unexpected", "selected": sel.get("selected")})
    cmp = json.loads((HERE / "COMPARE30_SELECTION.json").read_text(encoding="utf-8"))
    ar = cmp.get("A_reproduction_vs_frozen", {})
    if ar.get("target", {}).get("diffs") != 0 or ar.get("reg", {}).get("diffs") != 0:
        problems.append({"issue": "A_eval_repro", "detail": ar.get("mismatches", [])[:3]})
    # folds
    fold_status = {}
    folds = json.loads((HERE / "COMPARE30_FOLDS.json").read_text(encoding="utf-8")) if (HERE / "COMPARE30_FOLDS.json").exists() else {"folds": {}}
    for fold in [f for f in args.completed_folds.split(",") if f]:
        sp, seed = fold.split("_")
        rid = f"B_{sp}_{seed}"
        p = HERE / f"TRAIN30_{rid}.json"
        log = HERE / "logs" / f"{rid}.jsonl"
        exp = HERE / "runs" / f"{rid}_s400.pt"
        ok = p.exists() and log.exists() and exp.exists()
        if ok:
            s = json.loads(p.read_text(encoding="utf-8"))
            st = [r for r in jl(log) if r.get("event") == "step"]
            ok = len(st) == 400 and st[-1]["weight_sha256"] == s["weight_sha256_final"]
            fv = folds.get("folds", {}).get(fold, {})
            if fold == "S02_1401":
                ev_ok = (HERE / "EVAL30_B_S02_1401_S02.json").exists() and \
                        (HERE / "EVAL30_B_S02_1401_regression.json").exists()
                tgt = cmp.get("arms", {}).get("B", {}).get("S02", {}) if cmp else {}
            else:
                ev_ok = bool(fv.get("target", {}).get("present") and fv.get("regression", {}).get("present"))
                tgt = fv.get("target", {}).get("B_selected", {}) if fv else {}
            if not ev_ok:
                problems.append({"issue": "fold_eval_missing", "fold": fold})
            fold_status[fold] = {"train_ok": ok, "eval_present": bool(ev_ok),
                                 "weight_sha256": s["weight_sha256_final"],
                                 "target": {k: tgt.get(k) for k in
                                            ("exact", "equiv", "top3", "confirm_ok", "confirm_err")}
                                 if tgt else None}
        else:
            problems.append({"issue": "missing_fold", "fold": fold})
            fold_status[fold] = {"train_ok": False}
    pkg = json.loads((HERE / "PURE_PUBLIC_PACKAGE_030.json").read_text(encoding="utf-8"))
    tar = HERE / "PURE_PUBLIC_PACKAGE_030.tar.gz"
    if not tar.exists() or sha_file(tar) != pkg["tar"]["sha256"]:
        problems.append({"issue": "package_tar_hash"})
    test = json.loads((HERE / "PURE_PUBLIC_TEST_030.json").read_text(encoding="utf-8"))
    if not test.get("all_ok"):
        problems.append({"issue": "pure_public_test", "checks": test.get("checks")})
    for f in ("REPORT.md", "CLOUD_TRIAL_AND_BILLING_030.md", "SELECTION_RULE_030.json", "train30.py"):
        if not (HERE / f).exists():
            problems.append({"issue": "missing_file", "file": f})
    out = {"task": "030 ZCode-A", "kind": "verify30", "fold_status": fold_status,
           "problems": problems, "all_ok": not problems}
    (HERE / "VERIFY_030.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "problems": problems[:5],
                      "folds": fold_status}, ensure_ascii=False))


if __name__ == "__main__":
    main()
