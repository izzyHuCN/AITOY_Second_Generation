"""031 ZCode-A · independent verification of deliverables."""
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
    problems = []
    cfg = json.loads((HERE / "CONFIG_031.json").read_text(encoding="utf-8"))
    for k, v in cfg["inputs"].items():
        p = D / k
        if not p.exists() or sha_file(p) != v["sha256"]:
            problems.append({"issue": "input_hash", "path": k})
    qmap = {}
    for line in (D / "030_总控验收" / "SHA256.txt").read_text(encoding="utf-8-sig").splitlines():
        parts = line.split()
        if len(parts) >= 2 and len(parts[0]) == 64:
            qmap[parts[-1]] = parts[0].lower()
    for name in ("031_任务单.md", "验收.md", "paired.csv", "pilot135.csv", "exposure.csv"):
        if sha_file(D / "030_总控验收" / name) != qmap.get(name):
            problems.append({"issue": "q_hash", "name": name})
    u = json.loads((HERE / "UNIFIED031.json").read_text(encoding="utf-8"))
    if not u.get("all_ok") or not u.get("q_paired_verify", {}).get("matches_q") or u.get("rows") != 1656:
        problems.append({"issue": "unified031", "all_ok": u.get("all_ok"),
                         "qmatch": u.get("q_paired_verify", {}).get("matches_q"), "rows": u.get("rows")})
    for f in ("AUDIT31_ASSETS.json", "AUDIT31_RUNS.json"):
        p = HERE / f
        if not p.exists() or not json.loads(p.read_text(encoding="utf-8")).get("all_ok"):
            problems.append({"issue": "audit_not_ok", "file": f})
    import torch
    for sp in ("S01", "S02", "S03", "S04"):
        rid = f"BAL_{sp}_1401"
        s = json.loads((HERE / f"TRAIN31_{rid}.json").read_text(encoding="utf-8"))
        st = [r for r in jl(HERE / "logs" / f"{rid}.jsonl") if r.get("event") == "step"]
        if len(st) != 400 or st[-1]["weight_sha256"] != s["weight_sha256_final"]:
            problems.append({"issue": "bal_train", "run": rid, "steps": len(st)})
        exp = HERE / "runs" / f"{rid}_s400.pt"
        if not exp.exists():
            problems.append({"issue": "bal_export", "run": rid})
        else:
            ck = torch.load(str(exp), map_location="cpu", weights_only=True)
            if ck.get("params") != 109629 or ck.get("weight_sha256") != s["weight_sha256_final"]:
                problems.append({"issue": "bal_export_weight", "run": rid})
        for setname in (sp, "regression"):
            if not (HERE / f"EVAL31_{rid}_{setname}.json").exists():
                problems.append({"issue": "bal_eval_missing", "run": rid, "set": setname})
    main = json.loads((HERE / "COMPARE31_MAIN.json").read_text(encoding="utf-8"))
    ab = json.loads((HERE / "COMPARE31_ABLATION.json").read_text(encoding="utf-8"))
    if len(main.get("folds", {})) != 4:
        problems.append({"issue": "main_folds"})
    if "P135_S02_1401_target" not in ab:
        problems.append({"issue": "ablation_eval_missing"})
    if "P135_S02_1401" in main.get("folds", {}):
        problems.append({"issue": "ablation_mixed_into_main"})
    for f in ("PUBLIC_SCALE_031.json", "SHUTDOWN_VERIFY_031.json"):
        p = HERE / f
        if not p.exists():
            problems.append({"issue": "missing", "file": f})
    if not json.loads((HERE / "SHUTDOWN_VERIFY_031.json").read_text(encoding="utf-8")).get("all_ok"):
        problems.append({"issue": "shutdown_verify"})
    if not (HERE / "REPORT.md").exists():
        problems.append({"issue": "report_missing"})
    for f in ("s01",):
        pass
    out = {"task": "031 ZCode-A", "kind": "verify31", "problems": problems, "all_ok": not problems}
    (HERE / "VERIFY_031.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "problems": problems[:5]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
