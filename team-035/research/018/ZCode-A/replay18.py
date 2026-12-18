"""018 ZCode-A · replay export for Harness-C.

Scoring side only: set/id/model/decision/spf/margin/top10 ids+scores. Reference
texts/intents/answers stay in KEYS_<tag>.jsonl, never mixed into the replay rows.
Writes REPLAY_HC_<tag>.jsonl and KEYS_HC_<tag>.jsonl.
"""
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main(tags):
    for tag in tags:
        p = HERE / f"EVAL18_{tag}.csv"
        if not p.exists():
            print("skip", tag)
            continue
        with p.open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        scoring, keys = [], []
        for r in rows:
            item = {"set": r["set"], "id": r["id"], "model": r["model"],
                    "weight_sha256": r["weight_sha256"], "pipeline_hash": r["pipeline_hash"],
                    "ranker": r["ranker"], "decision": r["decision"],
                    "spf": float(r["spf"]), "margin": float(r["margin"]),
                    "top1_tid": r["top1_tid"],
                    "candidates": [{"tid": r[f"cand{k}"], "score": float(r[f"cand{k}_score"])}
                                   for k in range(1, 11) if r.get(f"cand{k}")]}
            scoring.append(item)
            keys.append({"set": r["set"], "id": r["id"], "ref_v": r["ref_v"],
                         "ref_text": r["ref_text"], "ref_intent": r["ref_intent"],
                         "ref_answer": r["ref_answer"], "ref_context_text": r["ref_context_text"]})
        with (HERE / f"REPLAY_HC_{tag}.jsonl").open("w", encoding="utf-8") as f:
            for x in scoring:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
        with (HERE / f"KEYS_HC_{tag}.jsonl").open("w", encoding="utf-8") as f:
            for x in keys:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
        print(tag, len(scoring))


if __name__ == "__main__":
    main(sys.argv[1:] or [p.stem.replace("EVAL18_", "")
                          for p in sorted(HERE.glob("EVAL18_*.csv"))])
