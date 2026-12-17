"""022 ZCode-A · post-training verification of the fold logs/checkpoints."""
import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
Q = D / "021_总控验收"
C = D / "020" / "Codex"
X1_SHA = "b5c0d286f520a5b5db2a4144cf6383e3cbb4e09fc1beb293f2d07fe22822fb82"


def jsonl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8-sig").splitlines() if l.strip()]


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main():
    problems = []
    out = {"task": "022 ZCode-A", "kind": "verify22", "folds": {}, "problems": problems}
    # S04 20-step reproduction
    ref = [r for r in jsonl(C / "cached" / "redo" / "p1401.jsonl") if r.get("event") == "step"][:20]
    chk = [r for r in jsonl(HERE / "logs" / "check_s04_1401.jsonl") if r.get("event") == "step"]
    s04_bad = [a["step"] for a, b in zip(ref, chk)
               if a["weight_sha256"] != b["weight_sha256"] or a["loss"] != b["loss"]
               or a["frames_by_source"] != b["frames_by_source"]
               or a["ordered_pair_pcm"] != b["ordered_pair_pcm"]]
    out["s04_1401_20step"] = {"steps": len(chk), "mismatch": s04_bad}
    if s04_bad or len(chk) != 20:
        problems.append({"issue": "s04_repro", "mismatch": s04_bad})

    # colleague PCM set per speaker (200 candidate recordings)
    cand = csvrows(D / "018_录音预审" / "train_candidate.csv")
    held = {}
    for sp in ("S01", "S02", "S03"):
        held[sp] = {r["pcm_sha256"] for r in cand if r["speaker"] == sp}

    for seed in (1401, 1402):
        P = [r for r in jsonl(C / "cached" / "redo" / f"p{seed}.jsonl") if r.get("event") == "step"]
        K = [r for r in jsonl(C / "cached" / "logs" / f"k{seed}.jsonl") if r.get("event") == "step"]
        for sp in ("S01", "S02", "S03"):
            rid = f"{sp}_{seed}"
            lp = HERE / "logs" / f"{rid}.jsonl"
            if not lp.exists():
                continue
            steps = [r for r in jsonl(lp) if r.get("event") == "step"]
            start = jsonl(lp)[0]
            fold = {(int(r["step"]), int(r["slot_0based"])): r for r in csvrows(Q / f"{rid}.csv")}
            bad = {"count": len(steps) != 400, "init": start.get("init_sha256") != X1_SHA,
                   "common": 0, "pair": 0, "leak": 0, "weight": 0, "frames": 0}
            if bad["init"]:
                problems.append({"issue": "init", "fold": rid})
            for st in steps:
                s = st["step"]
                osamp = st["ordered_samples"]
                if len(osamp) != 21:
                    bad["count"] = True
                    continue
                for i, x in enumerate(osamp):
                    if i not in (15, 16):
                        if x["pcm_sha256"] != P[s - 1]["ordered_samples"][i]["pcm_sha256"]:
                            bad["common"] += 1
                    if x["pcm_sha256"] in held[sp]:
                        bad["leak"] += 1
                for slot in (15, 16):
                    fr = fold[(s, slot)]
                    if osamp[slot]["pcm_sha256"] != fr["pcm_sha256"] or osamp[slot]["id"].split("__")[0] != fr["V"]:
                        bad["pair"] += 1
                w = min(st["frames_k_pair"], st["frames_mixed_pair"]) / st["frames_mixed_pair"]
                if abs(st["pair_weight"] - w) > 1e-7 or st["pair_weight_num"] != min(st["frames_k_pair"], st["frames_mixed_pair"]) or st["pair_weight_den"] != st["frames_mixed_pair"]:
                    bad["weight"] += 1
                if st["frames_k_pair"] != K[s - 1]["frames_by_source"]["pair"]:
                    bad["frames"] += 1
                if st["frames_mixed_pair"] != st["frames_by_source"]["pair"]:
                    bad["frames"] += 1
            ck400 = HERE / "runs" / f"{rid}_s400.pt"
            ck200 = HERE / "runs" / f"{rid}_s200.pt"
            nsteps = sum(1 for _ in steps)
            if nsteps >= 200 and not ck200.exists():
                problems.append({"issue": "missing_ckpt200", "fold": rid})
            if nsteps >= 400 and not ck400.exists():
                problems.append({"issue": "missing_ckpt400", "fold": rid})
            if any(v for k, v in bad.items() if k != "count") or bad["count"]:
                problems.append({"issue": "fold_log", "fold": rid, "bad": bad})
            out["folds"][rid] = {"steps": nsteps, "bad": bad,
                                 "weight_sha_final": steps[-1]["weight_sha256"] if steps else None}
    out["all_ok"] = not problems
    (HERE / "VERIFY_022.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    print(json.dumps({"s04": out["s04_1401_20step"], "folds": {k: v["steps"] for k, v in out["folds"].items()},
                      "problems": problems, "all_ok": out["all_ok"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
