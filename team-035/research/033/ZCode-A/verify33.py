"""033 ZCode-A · independent verification of deliverables."""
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
    cfg = J("CONFIG_033.json")
    for k, v in cfg["inputs"].items():
        p = D / k
        if not p.exists() or sha_file(p) != v["sha256"]:
            problems.append({"issue": "input_hash", "path": k})
    for name, v in cfg.get("q_hash_check", {}).items():
        p = D / "032_总控验收" / name
        if not p.exists() or sha_file(p) != v["listed"]:
            problems.append({"issue": "q_hash", "name": name})
    emb = J("EMBED_ALIGNMENT_033.json")
    if not emb.get("all_ok") or not emb.get("conv_len_ok") or \
       emb.get("max_abs_logp_diff") != 0.0 or not emb.get("hidden_new_nonzero") or \
       not emb.get("learnability_ok") or not all(emb.get("exact_embedding_checks", {}).values()):
        problems.append({"issue": "embed_alignment"})
    aud = J("AUDIT33_RUNS.json")
    if not aud.get("all_ok"):
        problems.append({"issue": "audit33_runs", "n_problems": len(aud.get("problems", []))})
    for rid in ("W_S02_1401", "W_S04_1401"):
        r = aud.get("runs", {}).get(rid)
        if not r or not r.get("ok"):
            problems.append({"issue": "run_not_ok", "run": rid})
        for step in ("100", "200", "400"):
            if not (HERE / "runs" / f"{rid}_s{step}.pt").exists():
                problems.append({"issue": "missing_ckpt", "run": rid, "step": step})
    ev = J("EVAL33.json")
    if not ev.get("all_ok") or ev.get("rows") != 4968 or ev.get("folds") != ["S02", "S04"] or \
       ev.get("three_way_asserts", {}).get("mismatches") != 0:
        problems.append({"issue": "eval33", "all_ok": ev.get("all_ok"), "rows": ev.get("rows"),
                         "three_way": ev.get("three_way_asserts")})
    for kind in ("narrow32C", "wide33"):
        for st in (100, 200, 400):
            k = f"{kind}_s{st}"
            if k not in ev.get("metrics", {}) or ev["metrics"][k]["target_4fold"]["n"] != 400:
                problems.append({"issue": "eval_metrics", "key": k})
            for sp in ("S02", "S04"):
                if ev["per_fold"][f"{kind}_{sp}_s{st}"]["target"]["n"] != 200:
                    problems.append({"issue": "eval_per_fold", "key": f"{kind}_{sp}_s{st}"})
    evs = J("EVAL33_S02.json")
    if not evs.get("all_ok") or evs.get("folds") != ["S02"] or evs.get("rows") != 2484:
        problems.append({"issue": "eval33_s02"})
    if not (HERE / "S02_SINGLE_033.json").exists():
        problems.append({"issue": "s02_single_missing"})
    res = J("RESOURCE33.json")
    if res["params"]["wide_h96"]["params"] != 161021 or \
       res["params"]["narrow_x1"]["params"] != 109629:
        problems.append({"issue": "resource_params"})
    for k in ("baseline", "narrow", "wide"):
        if k not in res.get("runtime_memory_and_forward", {}):
            problems.append({"issue": "resource_child_missing", "kind": k})
    if not (HERE / "REPORT.md").exists():
        problems.append({"issue": "report_missing"})
    else:
        txt = (HERE / "REPORT.md").read_text(encoding="utf-8")
        for sec in ("严格门级嵌入", "单折 S02", "双折 S02+S04", "参数、MAC 与运行内存", "未做与缺口"):
            if sec not in txt:
                problems.append({"issue": "report_section_missing", "section": sec})
    out = {"task": "033 ZCode-A", "kind": "verify33", "problems": problems, "all_ok": not problems}
    (HERE / "VERIFY_033.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "n_problems": len(problems),
                      "problems": problems[:10]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
