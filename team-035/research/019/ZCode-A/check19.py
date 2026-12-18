"""019 ZCode-A · independent step check of the four 200-step logs against weights.csv.

For every step: pair PCM order, valid pair frames, weight, scaled loss = unscaled * weight,
and that the clip is applied (pre > 5, post == 5). Writes CHECK_019.json.
"""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = HERE.parents[1] / "018_总控验收"
WEIGHTS = R / "weights.csv"
BAD = []


def main():
    w = {(r["seed"], int(r["step"])): r for r in csv.DictReader(WEIGHTS.open(encoding="utf-8-sig"))}
    out = {"task": "019 ZCode-A", "kind": "step_check", "weights_sha256": None,
           "runs": {}, "problems": BAD}
    import hashlib
    out["weights_sha256"] = hashlib.sha256(WEIGHTS.read_bytes()).hexdigest()
    for rid, seed, arm in (("w19b_k1401", 1401, "control"), ("w19_p1401", 1401, "exp"),
                           ("w19b_k1402", 1402, "control"), ("w19_p1402", 1402, "exp")):
        p = HERE / "logs" / f"{rid}.jsonl"
        if not p.exists():
            out["runs"][rid] = "missing"
            continue
        rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines()
                if '"event": "step"' in l]
        bad = 0
        for r in rows:
            x = w[(str(seed), r["step"])]
            exp_pcm = x["k_pcm"] if arm == "control" else x["p_pcm"]
            exp_frames = int(x["synth_frames"] if arm == "control" else x["real_frames"])
            pew = float(x["k_weight"] if arm == "control" else x["p_weight"])
            ok = ("|".join(r["ordered_pair_pcm"]) == exp_pcm
                  and r["frames_by_source"]["pair"] == exp_frames
                  and abs(r["pair_weight"] - pew) <= 1e-6
                  and abs(r["pair_loss_scaled"] - r["pair_loss_unscaled"] * pew) < 0.02
                  and r["clip_before"] > 5.0 + 1e-6 and r["clip_after"] == 5.0)
            if not ok:
                bad += 1
                if bad <= 3:
                    BAD.append({"run": rid, "step": r["step"]})
        out["runs"][rid] = {"steps": len(rows), "bad_steps": bad}
    out["all_ok"] = not BAD and all(v.get("bad_steps", 1) == 0 for v in out["runs"].values()
                                    if isinstance(v, dict))
    (HERE / "CHECK_019.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
