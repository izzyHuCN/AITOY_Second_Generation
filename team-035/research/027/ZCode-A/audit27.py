"""027 ZCode-A · pre-training audit: 32 human SHAs, holds, V0001 replacement, isolation."""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fold27 as F
import train22 as T

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]


def main():
    h = F.human32_audit()
    problems = []
    if h["bad_sha"]:
        problems.append({"issue": "human32_sha", "bad": h["bad_sha"]})
    cand = T.csvrows(D / "018_录音预审" / "train_candidate.csv")
    dev = T.csvrows(D / "018_录音预审" / "dev.csv")
    held = {sp: {r["pcm_sha256"] for r in cand if r["speaker"] == sp} for sp in ("S01", "S02", "S03")}
    held["S04"] = {r["pcm_sha256"] for r in dev if r["speaker"] == "S04"}
    repl_plan, repl = F.replacement_rows()
    # exclusion list check for replacement audio
    exc = set()
    adm = D / "013" / "ZCode-C" / "admission"
    for p in (adm / "BLOCKED.jsonl",):
        if p.exists():
            exc |= {json.loads(l)["sha256"] for l in p.read_text(encoding="utf-8").splitlines() if l.strip()}
    for name in ("CONFLICTS_371.csv", "CONFLICTS_539.csv"):
        p = adm / name
        if p.exists():
            exc |= {r["sha256"] for r in T.csvrows(p)}
    ban = D / "012R_总控复核" / "004_复核隔离.csv"
    if ban.exists():
        exc |= {r["sha256"] for r in T.csvrows(ban)}
    iso = D / "012R_跨批隔离清单.csv"
    if iso.exists():
        exc |= {r.get("wav_sha256") or r.get("sha256") for r in T.csvrows(iso)}

    out = {"task": "027 ZCode-A", "kind": "audit27", "human32": {
        "n": h["n"], "bad_sha": h["bad_sha"], "not_approved": h["not_approved"]},
        "replacement": {k: {"file_sha256": v["file_sha256"], "pcm_sha256": v["pcm"],
                            "in_exclusion_lists": v["file_sha256"] in exc}
                        for k, v in repl.items()},
        "folds": {}, "problems": problems}
    folds = [("S02", "1401"), ("S02", "1402"), ("S04", "1401"), ("S04", "1402"),
             ("S01", "1401"), ("S01", "1402"), ("S03", "1401"), ("S03", "1402")]
    for sp, seed in folds:
        streams, meta = F.build_streams(sp, seed, 400, original=False)
        hold_leak = []
        held_leak = []
        hmap = 0
        for s in streams:
            if len(s["rows"]) != 21:
                problems.append({"fold": f"{sp}_{seed}", "step": s["step"], "issue": "slots"})
            for r in s["rows"]:
                pcm = r["pcm"]
                if pcm in h["holds_pcm"]:
                    hold_leak.append({"step": s["step"], "id": r["id"], "pcm": pcm[:12]})
                if pcm in held[sp]:
                    held_leak.append({"step": s["step"], "id": r["id"], "pcm": pcm[:12]})
            hmap ^= int(hashlib.sha256("|".join(x["pcm"] for x in s["rows"]).encode()).hexdigest(), 16)
        # include replacement list of applied units
        applied_steps = sorted(a["step"] for a in meta["applied"])
        rec = {"steps": len(streams), "replaced_units": meta["replaced_units"],
               "replaced_steps": applied_steps, "hold_pcm_leak": len(hold_leak),
               "heldout_pcm_leak": len(held_leak),
               "stream_xor_sha": f"{hmap:064x}"}
        out["folds"][f"{sp}_{seed}"] = rec
        if hold_leak or held_leak:
            problems.append({"fold": f"{sp}_{seed}", "issue": "leak",
                             "hold": hold_leak[:3], "heldout": held_leak[:3]})
    out["all_ok"] = not problems
    (HERE / "AUDIT_027.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8")
    print(json.dumps({"human32_bad": len(h["bad_sha"]), "not_approved": len(h["not_approved"]),
                      "repl": {k: v["in_exclusion_lists"] for k, v in out["replacement"].items()},
                      "folds": {k: {x: v[x] for x in ("replaced_units", "hold_pcm_leak",
                                                      "heldout_pcm_leak")}
                               for k, v in out["folds"].items()},
                      "problems": problems[:3], "all_ok": out["all_ok"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
