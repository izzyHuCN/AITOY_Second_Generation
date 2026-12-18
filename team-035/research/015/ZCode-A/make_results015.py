"""015 ZCode-A · build RESULTS_015.md from the eval artifacts (no inference here)."""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE / "trainpkg_v5"
ORDER = ["diag40", "train160", "hist98", "f011", "oos50"]
ARMS = [("x1", "X1"), ("c1401_v5", "control 1401"), ("t1401_v5", "treat 1401"),
        ("c1402_v5", "control 1402"), ("t1402_v5", "treat 1402")]


def jl(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def rows(tag):
    p = PKG / f"EVAL5_{tag}.csv"
    if not p.exists():
        return {}
    return {(r["set"], r["id"]): r for r in csv.DictReader(p.open(encoding="utf-8-sig"))}


def main():
    sets = {t: (jl(PKG / f"EVAL5_{t}.json") or {}).get("sets", {}) for t, _ in ARMS}
    L = ["# 015 ZCode-A 结果（自动生成）", "",
         "每套集合各自分母；`exact/equiv/top3` = 严格同 V / 同意图同答案 / 前三含正确。", "",
         "| 集合 | " + " | ".join(lbl for _, lbl in ARMS) + " |",
         "|---|" + "---|" * len(ARMS)]
    for s in ORDER:
        cells = []
        for t, _ in ARMS:
            v = sets[t].get(s)
            cells.append(f"{v['exact']}/{v['equiv']}/{v['top3']} (n={v['n']})" if v else "—")
        L.append(f"| {s} | " + " | ".join(cells) + " |")
    L += ["", "## 50 / 100 / 200 步（seed 1401，diag40）", "",
          "| 步 | control equiv | control top3 | treat equiv | treat top3 | X1 equiv |",
          "|---:|---:|---:|---:|---:|---:|"]
    x1 = sets["x1"].get("diag40", {})
    for step in (50, 100, 200):
        c = jl(PKG / f"EVAL5_s{step}_c1401_v5.json") if step < 200 else jl(PKG / "EVAL5_c1401_v5.json")
        t = jl(PKG / f"EVAL5_s{step}_t1401_v5.json") if step < 200 else jl(PKG / "EVAL5_t1401_v5.json")
        cv = ((c or {}).get("sets") or {}).get("diag40", {})
        tv = ((t or {}).get("sets") or {}).get("diag40", {})
        L.append(f"| {step} | {cv.get('equiv', '—')} | {cv.get('top3', '—')} | "
                 f"{tv.get('equiv', '—')} | {tv.get('top3', '—')} | {x1.get('equiv', '—')} |")
    L += ["", "## 逐条救回与丢失（同一步数、同集合）", "",
          "| 集合 | 对比 | 救回 | 丢失 | 净 |", "|---|---|---|---:|"]
    for s in ORDER:
        for arm, base in (("t1401_v5", "c1401_v5"), ("t1401_v5", "x1"),
                          ("t1402_v5", "c1402_v5"), ("t1402_v5", "x1")):
            A, B = rows(arm), rows(base)
            if not A or not B:
                continue
            ids = [i for (k, i) in A if k == s and (k, i) in B]
            wins = [i for i in ids if int(A[(s, i)]["equiv"]) and not int(B[(s, i)]["equiv"])]
            loss = [i for i in ids if int(B[(s, i)]["equiv"]) and not int(A[(s, i)]["equiv"])]
            L.append(f"| {s} | {arm} vs {base} | {', '.join(wins) or '—'} | {', '.join(loss) or '—'} | {len(wins) - len(loss)} |")
    L += ["", "## 错误确认（confirm 且不一致）", "",
          "| 集合 | " + " | ".join(lbl for _, lbl in ARMS) + " |", "|---|" + "---|" * len(ARMS)]
    for s in ORDER:
        cells = []
        for t, _ in ARMS:
            rs = [r for (k, _i), r in rows(t).items() if k == s]
            cells.append(str(sum(1 for r in rs if r["decision"] == "confirm" and not int(r["equiv"]))) if rs else "—")
        L.append(f"| {s} | " + " | ".join(cells) + " |")
    (HERE / "RESULTS_015.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[:12]))


if __name__ == "__main__":
    main()
