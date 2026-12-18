"""017 ZCode-A · results table for the fixed-budget substitution experiment.

Reads EVAL7_* (017 runs) and writes RESULTS_017.md with the four required sets
(diag40 / hist98 / first100 / OOS50) at 50, 100 and 200 steps, plus gain/loss lists
against the same-seed control.
"""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SETS = ["diag40", "hist98", "f011", "oos50"]


def j(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def sets_of(tag):
    return (j(HERE / f"EVAL7_{tag}.json") or {}).get("sets", {})


def rows_of(tag):
    p = HERE / f"EVAL7_{tag}.csv"
    if not p.exists():
        return {}
    return {(r["set"], r["id"]): r for r in csv.DictReader(p.open(encoding="utf-8-sig"))}


def main():
    tags = {}
    for seed in (1401, 1402):
        for arm in ("k", "p"):
            for step in (50, 100, 200):
                t = f"{arm}{seed}_s{step}"
                tags[t] = sets_of(t)
    L = ["# 017 ZCode-A 结果（固定预算替换实验）", "",
         "每步 21 个位；实验臂把 9 个旧位置中的最后 2 个换成公共短句，其余不动。"
         "集合各自分母；`strict/same-answer/top3`。", "",
         "| 步 | 臂 | diag40 | hist98 | first100 | OOS50 自动应答 |",
         "|---:|---|---|---|---|---:|"]
    for step in (50, 100, 200):
        for arm, label in (("k", "对照(015 五次混训)"), ("p", "实验(替换 2 旧→public)")):
            for seed in (1401, 1402):
                s = tags.get(f"{arm}{seed}_s{step}", {})
                def cell(name):
                    v = s.get(name)
                    if not v:
                        return "—"
                    if name == "oos50":
                        return str(v["decision"].get("accept", 0))
                    return f"{v['exact']}/{v['equiv']}/{v['top3']}"
                L.append(f"| {step} | {label}·{seed} | {cell('diag40')} | {cell('hist98')} | {cell('f011')} | {cell('oos50')} |")
    L += ["", "## 200 步增失（实验 vs 同种子对照）", "",
          "| 种子 | 集合 | 救回 | 丢失 | 净 |", "|---|---|---|---:|"]
    for seed in (1401, 1402):
        A = rows_of(f"p{seed}_s200")
        B = rows_of(f"k{seed}_s200")
        for s in SETS:
            if not A or not B:
                continue
            ids = [i for (k, i) in A if k == s and (k, i) in B]
            wins = [i for i in ids if int(A[(s, i)]["equiv"]) and not int(B[(s, i)]["equiv"])]
            loss = [i for i in ids if int(B[(s, i)]["equiv"]) and not int(A[(s, i)]["equiv"])]
            L.append(f"| {seed} | {s} | {', '.join(wins) or '—'} | {', '.join(loss) or '—'} | {len(wins) - len(loss)} |")
    (HERE / "RESULTS_017.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[:12]))


if __name__ == "__main__":
    main()
