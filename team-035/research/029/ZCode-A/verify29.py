"""029 ZCode-A · independent verification of all deliverables (excluding DONE itself)."""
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


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def state_sha(model):
    h = hashlib.sha256()
    sd = model.state_dict()
    for k in sorted(sd):
        t = sd[k].detach().cpu().contiguous()
        h.update(k.encode())
        h.update(str(tuple(t.shape)).encode())
        h.update(t.numpy().tobytes())
    return h.hexdigest()


def main():
    problems = []
    cfg = json.loads((HERE / "CONFIG_029.json").read_text(encoding="utf-8"))
    # input hashes
    for k, v in cfg["inputs"].items():
        p = D / k
        if not p.exists() or sha_file(p) != v["sha256"]:
            problems.append({"issue": "input_hash", "path": k})
    # Q hashes from SHA256.txt
    qtxt = (D / "028_总控验收" / "SHA256.txt").read_text(encoding="utf-8-sig").splitlines()
    qmap = {}
    for line in qtxt:
        parts = line.split()
        if len(parts) >= 2 and len(parts[0]) == 64:
            qmap[parts[-1]] = parts[0].lower()
    for name in ("029_任务单.md", "验收.md"):
        if qmap.get(name) != sha_file(D / "028_总控验收" / name):
            problems.append({"issue": "q_hash", "name": name})
    # pool / coverage / pairs
    vp = json.loads((HERE / "VERIFY_POOL_029.json").read_text(encoding="utf-8"))
    if not vp.get("all_ok"):
        problems.append({"issue": "verify_pool_not_ok", "detail": vp.get("problems")[:2]})
    pool = csvrows(HERE / "PORTABLE_PUBLIC_POOL_029.csv")
    if len(pool) != 17417:
        problems.append({"issue": "pool_rows", "n": len(pool)})
    cov = csvrows(HERE / "TARGET_SENTENCE_VOICE_COVERAGE_029.csv")
    if len(cov) != 1000 or len({r["V"] for r in cov}) != 1000:
        problems.append({"issue": "coverage_rows"})
    missing = sorted(r["V"] for r in cov if int(r["local_clean_voice_count"]) == 0)
    if len(missing) != 11:
        problems.append({"issue": "missing_count", "n": len(missing)})
    pair = csvrows(HERE / "CONFUSABLE_PAIR_SAMPLING_029.csv")
    if len(pair) != 20:
        problems.append({"issue": "pair_rows", "n": len(pair)})
    front = json.loads((HERE / "FRONTEND_VERSION_029.json").read_text(encoding="utf-8"))
    if front["version"] != "007-pipeline-v2-trimonly" or front["param_hash"] != "06ba6c1b4ce7c054":
        problems.append({"issue": "frontend"})
    # dry-run bundle
    dry = json.loads((HERE / "CLOUD_BUNDLE_DRY_RUN_029.json").read_text(encoding="utf-8"))
    if not dry.get("ok") or dry.get("validation_errors"):
        problems.append({"issue": "cloud_bundle_dryrun", "detail": dry.get("validation_errors")[:2]})
    # init provenance
    prov = json.loads((HERE / "INIT_PROVENANCE_029.json").read_text(encoding="utf-8"))
    if prov["init_checkpoint"]["sha256"] != cfg["inputs"]["zcode-gpu-006/runs/ctc6_t2long_s30000.pt"]["sha256"]:
        problems.append({"issue": "init_sha"})
    if prov["source_training"]["private_user_rows"] != 0 or not prov["source_training"]["used_rows_matches_ckpt_rows"]:
        problems.append({"issue": "init_provenance"})
    # resume equivalence logs
    req = json.loads((HERE / "RESUME_EQUIV_029.json").read_text(encoding="utf-8"))
    c = [r for r in jl(HERE / "logs" / "resume29_continuous.jsonl")]
    a = [r for r in jl(HERE / "logs" / "resume29_split_part1.jsonl")]
    b = [r for r in jl(HERE / "logs" / "resume29_split_part2.jsonl")]
    def strip(rs):
        return [{k: v for k, v in r.items() if k != "wall_s"} for r in rs]
    if len(c) != 40 or len(a) != 20 or len(b) != 20:
        problems.append({"issue": "log_lengths", "c": len(c), "a": len(a), "b": len(b)})
    if strip(c[:20]) != strip(a) or strip(c[20:]) != strip(b):
        problems.append({"issue": "log_equivalence"})
    if not req.get("all_equal") or req["state"]["final_weight_max_abs_diff"] != 0.0:
        problems.append({"issue": "resume_not_equal"})
    # check checkpoint state hashes independently
    try:
        import sys
        sys.path.insert(0, str(HERE))
        import torch
        sd_c = torch.load(HERE / "runs" / "resume29_continuous_s40.pt", map_location="cpu", weights_only=True)
        sd_s = torch.load(HERE / "runs" / "resume29_split_s40.pt", map_location="cpu", weights_only=True)
        for k in sd_c["model"]:
            if not torch.equal(sd_c["model"][k], sd_s["model"][k]):
                problems.append({"issue": "ckpt_weight_diff", "key": k})
                break
        if sd_c["step"] != 40 or sd_s["step"] != 40:
            problems.append({"issue": "ckpt_step"})
    except Exception as e:
        problems.append({"issue": "ckpt_load", "error": f"{type(e).__name__}: {e}"})
    # aux head
    aux = json.loads((HERE / "AUX_HEAD_029.json").read_text(encoding="utf-8"))
    if aux["proposal"]["head_params"] != 7869 or aux["x1_param_breakdown"]["total"] != 109629:
        problems.append({"issue": "aux_params"})
    if "RuntimeError" not in aux["prototype_check"]["existing_train2_intent_aux_shape_test"]:
        problems.append({"issue": "aux_old_bug_check"})
    # required files present
    for f in ("REPORT.md", "POOL_SUMMARY_029.json", "ATTRIBUTION_AND_LICENSE_029.md",
              "GPU_BOUNDARY_AND_RUNBOOK_029.md", "COST_ESTIMATE_029.json", "cuda_selfcheck_local.json",
              "SAME_TEXT_DIFF_VOICE_SAMPLES_029.csv", "CONFUSABLE_PAIR_TARGET_DETAIL_029.csv"):
        if not (HERE / f).exists():
            problems.append({"issue": "missing_file", "file": f})
    out = {"task": "029 ZCode-A", "kind": "verify29",
           "inputs_checked": len(cfg["inputs"]), "pool_rows": len(pool),
           "coverage_missing": missing, "pair_rows": len(pair),
           "resume_all_equal": bool(req.get("all_equal")),
           "aux_head_params": aux["proposal"]["head_params"],
           "problems": problems, "all_ok": not problems}
    (HERE / "VERIFY_029.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "problems": problems[:5],
                      "inputs_checked": out["inputs_checked"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
