"""030 ZCode-A · extract pure-public package to empty temp dir and run tests.

Verifies: hash/license validation, random-init 8 vs 4+4 resume equality, wrong
hash refusal, old-weight refusal, timeout exit, and absence of workspace/private
references in the package executable/manifest.
"""
import csv
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
TAR = HERE / "PURE_PUBLIC_PACKAGE_030.tar.gz"
PY = sys.executable


def sha_file(p):
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def run(cmd, cwd, timeout=300):
    t0 = time.time()
    p = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=timeout)
    return {"cmd": cmd, "cwd": str(cwd), "rc": p.returncode,
            "stdout": p.stdout[-4000:], "stderr": p.stderr[-4000:],
            "wall_s": round(time.time() - t0, 3)}


def jl(p):
    with Path(p).open(encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def main():
    tmp = Path(tempfile.mkdtemp(prefix="pure_public_030_"))
    logdir = HERE / "logs" / "pure_public_030"
    logdir.mkdir(parents=True, exist_ok=True)
    out = {"task": "030 ZCode-A", "kind": "pure_public_package_test",
           "tar": {"path": str(TAR), "sha256": sha_file(TAR), "bytes": TAR.stat().st_size},
           "temp_dir": str(tmp), "tests": {}}
    with tarfile.open(TAR, "r:gz") as tf:
        tf.extractall(tmp)
    pkg = tmp / "pure_public_package"
    out["package_dir"] = str(pkg)
    out["files_extracted"] = sum(1 for p in pkg.rglob("*") if p.is_file())
    # independence scan of executable/manifest
    bad = []
    for f in ("public_train.py", "frontend.py", "model_x1.py"):
        txt = (pkg / f).read_text(encoding="utf-8")
        for tok in ("真人定向采集", "C:\\AITOY", "/c/AITOY", "17417", "ctc6_t2long", "target_real", "S05"):
            if tok in txt:
                bad.append({"file": f, "token": tok})
    for r in csv.DictReader((pkg / "manifest.csv").open(encoding="utf-8")):
        rel = r["audio_relpath"]
        if rel.startswith("/") or ":" in rel or "\\" in rel or ".." in rel.split("/"):
            bad.append({"file": "manifest.csv", "token": rel})
        for tok in ("真人定向采集", "17417", "zcode-gpu-006", "ctc6_t2long", "target_real", "S05"):
            if tok in rel or tok in r["license_name"]:
                bad.append({"file": "manifest.csv", "token": tok})
    out["independence_scan_bad"] = bad
    # 1 verify-only
    out["tests"]["verify_only"] = run([PY, "-I", "public_train.py", "--verify-only"], pkg)
    # 2 continuous 8
    out["tests"]["continuous8"] = run([PY, "-I", "public_train.py", "--steps", "8", "--seed", "20261215",
                                       "--out", "run/cont.pt", "--log", "run/cont.jsonl"], pkg)
    # 3 split 4 then resume to 8
    out["tests"]["split4"] = run([PY, "-I", "public_train.py", "--steps", "4", "--seed", "20261215",
                                  "--out", "run/s4.pt", "--log", "run/split.jsonl"], pkg)
    out["tests"]["resume8"] = run([PY, "-I", "public_train.py", "--resume", "run/s4.pt", "--steps", "8",
                                   "--seed", "20261215", "--out", "run/s8.pt", "--log", "run/split.jsonl"], pkg)
    if (pkg / "run" / "cont.jsonl").exists():
        (logdir / "cont.jsonl").write_text((pkg / "run" / "cont.jsonl").read_text(encoding="utf-8"), encoding="utf-8")
    if (pkg / "run" / "split.jsonl").exists():
        (logdir / "split.jsonl").write_text((pkg / "run" / "split.jsonl").read_text(encoding="utf-8"), encoding="utf-8")
    cont = [r for r in jl(pkg / "run" / "cont.jsonl") if r.get("event") == "step"]
    split = [r for r in jl(pkg / "run" / "split.jsonl") if r.get("event") == "step"]
    out["equivalence"] = {
        "continuous_steps": len(cont), "split_steps": len(split),
        "step_records_equal": cont == split,
        "all_used_full_batch": all(r["used"] == 4 and r["skipped"] == 0 for r in cont),
        "losses_finite": all(isinstance(r["loss"], float) for r in cont),
        "cont_final": json.loads(out["tests"]["continuous8"]["stdout"].strip().splitlines()[-1])
        if out["tests"]["continuous8"]["rc"] == 0 else None,
        "split_final": json.loads(out["tests"]["resume8"]["stdout"].strip().splitlines()[-1])
        if out["tests"]["resume8"]["rc"] == 0 else None,
    }
    eq = out["equivalence"]
    eq["final_weight_equal"] = bool(eq["cont_final"] and eq["split_final"] and
                                    eq["cont_final"]["final_weight_sha256"] == eq["split_final"]["final_weight_sha256"])
    # 4 wrong hash (tamper manifest hash in place, then restore)
    manp = pkg / "manifest.csv"
    backup = manp.read_text(encoding="utf-8")
    rows = list(csv.DictReader(backup.splitlines()))
    rows[0]["file_sha256"] = "0" * 64
    with manp.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    out["tests"]["wrong_hash"] = run([PY, "-I", "public_train.py", "--verify-only"], pkg)
    manp.write_text(backup, encoding="utf-8")
    # 5 refuse old weight: copy old 006 synthetic-only checkpoint to temp outside package
    old_src = D / "zcode-gpu-006" / "runs" / "ctc6_t2long_s30000.pt"
    old_dst = tmp / "old006.pt"
    shutil.copy2(old_src, old_dst)
    out["tests"]["refuse_old_weight"] = run([PY, "-I", "public_train.py", "--resume", str(old_dst),
                                             "--steps", "8", "--seed", "20261215",
                                             "--out", "run/old.pt", "--log", "run/old.jsonl"], pkg)
    out["old_weight_copy_sha256"] = sha_file(old_dst)
    # 6 timeout
    out["tests"]["timeout"] = run([PY, "-I", "public_train.py", "--steps", "8", "--seed", "20261215",
                                   "--timeout-seconds", "0.001", "--out", "run/to.pt",
                                   "--log", "run/to.jsonl"], pkg)
    checks = {
        "verify_only_rc0": out["tests"]["verify_only"]["rc"] == 0 and '"verified_rows": 128' in out["tests"]["verify_only"]["stdout"],
        "continuous_rc0": out["tests"]["continuous8"]["rc"] == 0,
        "split_rc0": out["tests"]["split4"]["rc"] == 0 and out["tests"]["resume8"]["rc"] == 0,
        "equivalence_ok": eq["step_records_equal"] and eq["final_weight_equal"] and eq["all_used_full_batch"]
                           and eq["continuous_steps"] == eq["split_steps"] == 8,
        "wrong_hash_rc2": out["tests"]["wrong_hash"]["rc"] == 2 and "HASH_MISMATCH" in out["tests"]["wrong_hash"]["stdout"],
        "old_weight_rc4": out["tests"]["refuse_old_weight"]["rc"] == 4 and
                           "REFUSE_OLD_WEIGHT" in out["tests"]["refuse_old_weight"]["stdout"],
        "timeout_rc3": out["tests"]["timeout"]["rc"] == 3 and "TIMEOUT" in out["tests"]["timeout"]["stdout"],
        "independence_ok": not bad,
    }
    out["checks"] = checks
    out["all_ok"] = all(checks.values())
    # copy package info
    if (pkg / "PACKAGE_INFO.json").exists():
        shutil.copy2(pkg / "PACKAGE_INFO.json", HERE / "PURE_PUBLIC_PACKAGE_INFO_030.json")
    (HERE / "PURE_PUBLIC_TEST_030.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                                   encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "checks": checks,
                      "temp_dir": str(tmp), "equivalence": {k: eq[k] for k in ("step_records_equal",
                      "final_weight_equal", "continuous_steps", "split_steps", "all_used_full_batch")}},
                     ensure_ascii=False))
    # Do not delete temp dir automatically: record it; user can inspect; tests wrote run/ under it.
    return 0 if out["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
