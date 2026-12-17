"""019 ZCode-A · fp16 (018) vs fp32 (019) evaluation difference, old checkpoints.

018 evaluations reused a float16 feature cache. Every 018 final2 checkpoint is re-scored
in 019 with a float32 cache, and this script lists every changed first candidate /
decision / same-answer item. V0306 is called out explicitly.
"""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
A = HERE.parents[1] / "018" / "ZCode-A"
MAP = {"user64_orig": "user_orig", "user64_para": "user_para"}


def load(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return {(MAP.get(r["set"], r["set"]), r["id"]): r for r in csv.DictReader(f)}


def main():
    out = {"task": "019 ZCode-A", "kind": "precision_fp16_vs_fp32",
           "note": "018 used fp16 feature cache; 019 re-reads the same PCM with an fp32 cache",
           "arms": {}}
    for arm in ("k1401", "p1401", "k1402", "p1402"):
        old = load(A / f"EVAL18_final2_{arm}.csv")
        new = load(HERE / f"EVAL19_final2_{arm}.csv")
        shared = sorted(set(old) & set(new))
        ch = {"top1": [], "decision": [], "equiv": []}
        for k in shared:
            if old[k]["top1_tid"] != new[k]["top1_tid"]:
                ch["top1"].append({"set": k[0], "id": k[1], "old": old[k]["top1_tid"],
                                   "new": new[k]["top1_tid"]})
            if old[k]["decision"] != new[k]["decision"]:
                ch["decision"].append({"set": k[0], "id": k[1], "old": old[k]["decision"],
                                       "new": new[k]["decision"]})
            if old[k]["equiv"] != new[k]["equiv"]:
                ch["equiv"].append({"set": k[0], "id": k[1], "old": old[k]["equiv"],
                                    "new": new[k]["equiv"]})
        v = [x for x in ch["top1"] + ch["decision"] if x["id"] == "V0306"]
        out["arms"][arm] = {"shared_rows": len(shared),
                            "changed_top1": len(ch["top1"]),
                            "changed_decision": len(ch["decision"]),
                            "changed_equiv": len(ch["equiv"]),
                            "top1_changes": ch["top1"], "decision_changes": ch["decision"],
                            "equiv_changes": ch["equiv"], "v0306": v,
                            "v0306_now": [dict(new[k]) for k in new if k[1] == "V0306"]}
    (HERE / "PRECISION_019.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                             encoding="utf-8")
    print(json.dumps({a: {k: v[k] for k in ("shared_rows", "changed_top1", "changed_decision",
                                            "changed_equiv")} for a, v in out["arms"].items()},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
