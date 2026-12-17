"""027 ZCode-A · verify completed training logs/checkpoints."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fold27 as F27

SP_SEEDS = [("S02", "1401"), ("S02", "1402"), ("S04", "1401"), ("S04", "1402"),
            ("S01", "1401"), ("S01", "1402"), ("S03", "1401"), ("S03", "1402")]


def jl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def main():
    out = {"task": "027 ZCode-A", "kind": "verify27", "folds": {}, "problems": []}
    cache = {}
    for sp, seed in SP_SEEDS:
        if (sp, seed) not in cache:
            streams, meta = F27.build_streams(sp, seed, 400, original=False)
            cache[(sp, seed)] = ([[r["pcm"] for r in s["rows"]] for s in streams], meta)
        exp_pcms, meta = cache[(sp, seed)]
        for arm in ("A", "B"):
            rid = f"{arm}_{sp}_{seed}"
            lp = HERE / "logs" / f"{rid}.jsonl"
            if not lp.exists():
                continue
            allr = jl(lp)
            st = [r for r in allr if r.get("event") == "step"]
            start = allr[0]
            bad = {"steps": len(st) != 400, "arm": start.get("arm") != arm,
                   "augment": start.get("augment") != (arm == "B"),
                   "pcm": 0, "slots": 0, "aug": 0, "pairweight": 0, "rng": 0}
            for i, r in enumerate(st):
                osamp = r.get("ordered_samples", [])
                if len(osamp) != 21:
                    bad["slots"] += 1
                    continue
                if [x["pcm_sha256"] for x in osamp] != exp_pcms[i]:
                    bad["pcm"] += 1
                if arm == "A" and (r.get("augment") or r.get("aug_map")):
                    bad["aug"] += 1
                if arm == "B":
                    am = r.get("aug_map") or []
                    bm = r.get("aug_bitmap")
                    if len(am) != 13 or len(bm or "") != 13:
                        bad["aug"] += 1
                    else:
                        for x in am:
                            if x["masked"]:
                                if x["group"] not in ("old", "new") or not (0 <= x["start"] < x["end"] <= 40) \
                                        or not (2 <= x["end"] - x["start"] <= 4):
                                    bad["aug"] += 1
                kf, mf, num, den = r["frames_k_pair"], r["frames_mixed_pair"], r["pair_weight_num"], r["pair_weight_den"]
                if num != min(kf, mf) or den != mf or abs(r["pair_weight"] - num / den) > 1e-9:
                    bad["pairweight"] += 1
            sump = HERE / f"TRAIN27_{rid}.json"
            s = json.loads(sump.read_text(encoding="utf-8")) if sump.exists() else {}
            if s and (not s.get("global_rng_unchanged") or not s.get("augmentation_preserves_global_rng", False)):
                bad["rng"] += 1
            ck = [(HERE / "runs" / f"{rid}_s{s}.pt").exists() for s in (200, 400)]
            if not all(ck):
                out["problems"].append({"run": rid, "issue": "missing_ckpt", "ck": ck})
            if s and st and s.get("weight_sha256_final") != st[-1]["weight_sha256"]:
                out["problems"].append({"run": rid, "issue": "weight_sha"})
            if any(v for k, v in bad.items() if k not in ("steps", "arm", "augment") and v) or bad["steps"] or bad["arm"] or bad["augment"]:
                out["problems"].append({"run": rid, "issue": "log", "bad": bad})
            out["folds"][rid] = {"steps": len(st), "bad": bad,
                                  "replaced_units": start.get("replacement", {}).get("replaced_units"),
                                  "aug_stats": s.get("aug_stats", {}) if s else None,
                                  "wall_s": s.get("wall_s") if s else None,
                                  "global_rng_unchanged": s.get("global_rng_unchanged") if s else None}
    out["all_ok"] = not out["problems"]
    (HERE / "VERIFY_027.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    print(json.dumps({"folds": {k: v["steps"] for k, v in out["folds"].items()},
                      "problems": out["problems"][:3], "all_ok": out["all_ok"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
