"""Dry-run of D stream construction (no training) for one fold, to validate cap8 logic early."""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import train32 as T32  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--speaker", default="S02")
    ap.add_argument("--seed", type=int, default=1401)
    ap.add_argument("--steps", type=int, default=400)
    args = ap.parse_args()
    torch.set_num_threads(1)
    pipe = json.loads((T32.D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    ld = T32.T22.loader5.CleanLoader(pipe, cache_dir=str(HERE / "featcache"))
    ld.memos = {}
    old, new = ld.target_old(), ld.new200()
    local = T32.T22.local_pool()
    base = T32.T22.build_fold(args.speaker, args.seed, args.steps, old, new, local)
    schedule, sched_stats = T32.build_synth_schedule(args.steps, args.seed)
    pools = T32.T31.build_speaker_pools(old, new, args.speaker, args.seed)
    bal_streams, bal_stats, _ = T32.T31.apply_balanced(base, pools, args.seed, args.steps)
    c_streams, _ = T32.apply_no_tail(bal_streams, schedule)
    d_streams, cap_stats, cap_meta = T32.apply_colleague_cap8(c_streams, pools, cap=8)
    col_pcms = {r["pcm"] for sp, rows in pools.items() if sp != "USER" for r in rows}
    peak = T32.actual_peak_including_pair2(d_streams, col_pcms)
    # verify constraints
    bad = 0
    max_col_13 = Counter()
    slots_total = 0
    for s in d_streams:
        assert len(s["rows"]) == 21
        assert len(s["pair"]) == 2 and len(s["synth"]) == 6
        col13 = Counter()
        for slot in list(range(0, 9)) + list(range(17, 21)):
            r = s["rows"][slot]
            p = T32.T22.ld_pcm(r)
            assert r.get("speaker") != "USER" or p in {x["pcm"] for x in pools["USER"]}
            if p in col_pcms:
                col13[p] += 1
            slots_total += 1
        for p, c in col13.items():
            max_col_13[p] += c
    max_use = max(max_col_13.values()) if max_col_13 else 0
    # verify pair2 and synth untouched vs C
    for a, b in zip(c_streams, d_streams):
        for slot in (15, 16):
            assert T32.T22.ld_pcm(a["rows"][slot]) == T32.T22.ld_pcm(b["rows"][slot])
        for j in range(6):
            assert a["rows"][9 + j]["id"] == b["rows"][9 + j]["id"]
    stats = {"speaker": args.speaker, "seed": args.seed, "steps": len(d_streams),
             "real_slots_total_13": slots_total, "colleague_max_uses_13slots": max_use,
             "colleague_cap_violation": int(max_use > 8),
             "cap_stats": cap_stats, "peak_including_pair2": peak,
             "bal_stats_summary": {k: bal_stats.get(k) for k in ("speakers", "draws") if k in bal_stats},
             "d_ok": bool(max_use <= 8 and slots_total == len(d_streams) * 13)}
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    (HERE / f"DRYRUN_D_{args.speaker}_{args.seed}.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
