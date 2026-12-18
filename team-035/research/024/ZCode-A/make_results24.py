"""024 ZCode-A · c250k vs 022 F results."""
import csv
import json
import statistics as st
from pathlib import Path

HERE = Path(__file__).resolve().parent


def j(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def rows(tag, pref="EVAL24_"):
    p = HERE / f"EVAL24_{tag}.csv"
    if not p.exists():
        p = HERE / f"EVAL23_{tag}.csv"
    if not p.exists():
        p = HERE.parents[1] / "023" / "ZCode-A" / f"EVAL23_{tag}.csv"
    if not p.exists():
        return {}
    with p.open(encoding="utf-8-sig") as f:
        return {(r["id"], r["kind"]): r for r in csv.DictReader(f)}


def protected(R, ids):
    """orig + peak04_wide merged equiv / nom counts."""
    eq = ok = err = 0
    for i in ids:
        o = R.get((i, "orig"))
        if not o:
            continue
        y = R.get((i, "peak04_wide"), o)
        eq += int(y["equiv"] == "1")
        ok += int(y["new"] == "confirm" and y["equiv"] == "1")
        err += int(y["new"] == "confirm" and y["equiv"] == "0")
    return eq, ok, err


def main():
    L = ["# 024 ZCode-A 结果（c250k vs X1/022 F，仅改宽度）", "",
         "四折双种子均从 X1 迁移（widen24 build_candidate，同折种子），400 步为主；"
         "冻结 P7 + 全 1000 句 CTC + peak04。对照 022 F（S04 为 020 P）。", "",
         "## 400 步（保护合并：原裁剪 + 触发宽裁剪）", "",
         "| 留出 | 种子 | 臂 | 原裁剪 严格/同答/前三 | 保护同答 | 保护 正确/错误提名 |",
         "|---|---|---|---:|---:|---|"]
    for sp in ("S04", "S01", "S02", "S03"):
        for seed in ("1401", "1402"):
            for role, tag, pref in (("022 F", f"022F_{sp}_{seed}", "EVAL23_"),
                                    ("C250", f"C250_{sp}_{seed}", "EVAL24_")):
                d = (j(HERE / f"EVAL24_{tag}.json") or j(HERE / f"EVAL23_{tag}.json")) if pref == "EVAL24_" else j(HERE.parents[1] / "023" / "ZCode-A" / f"EVAL23_{tag}.json")
                if not d:
                    L.append(f"| {sp} | {seed} | {role} | pending | — | — |")
                    continue
                o = d["orig"]
                R = rows(tag, pref)
                ids = sorted({k[0] for k in R if k[1] == "orig"})
                peq, pok, perr = protected(R, ids)
                L.append(f"| {sp} | {seed} | {role} | {o['exact']}/{o['equiv']}/{o['top3']} | {peq} | {pok}/{perr} |")
    L += ["", "## 200 步（仅 C250 与同折 022 200，若已有）", "",
          "| 留出 | 种子 | C250 原裁剪 严格/同答/前三 | C250 保护同答 | 022 200 同答 |", "|---|---|---|---|---|"]
    for sp in ("S04", "S01", "S02", "S03"):
        for seed in ("1401", "1402"):
            d = j(HERE / f"EVAL24_C250_{sp}_{seed}_200.json") or j(HERE / f"EVAL23_C250_{sp}_{seed}_200.json")
            f = j(HERE.parents[1] / "023" / "ZCode-A" / f"EVAL23_F_{sp}_{seed}_200.json")
            if not d:
                L.append(f"| {sp} | {seed} | pending | — | — |")
                continue
            o = d["orig"]
            R = rows(f"C250_{sp}_{seed}_200", "EVAL24_")
            ids = sorted({k[0] for k in R if k[1] == "orig"})
            peq, _, _ = protected(R, ids)
            L.append(f"| {sp} | {seed} | {o['exact']}/{o['equiv']}/{o['top3']} | {peq} | "
                     f"{f['orig']['equiv'] if f else '—'} |")
    L += ["", "## 400 步配对增失（C250 vs 022 F，同折同种子，保护合并）", "",
          "| 留出 | 种子 | 同答 F/C250 | 净 | 救回 | 丢失 |", "|---|---|---|---:|---|---|"]
    for sp in ("S04", "S01", "S02", "S03"):
        for seed in ("1401", "1402"):
            A = rows(f"022F_{sp}_{seed}", "EVAL23_")
            B = rows(f"C250_{sp}_{seed}", "EVAL24_")
            if not A or not B:
                continue
            ids = [i for (i, k) in B if k == "orig" and (i, "orig") in A]
            def hit(R, i):
                o = R.get((i, "orig")); w = R.get((i, "peak04_wide"))
                return (w or o)["equiv"] == "1"
            win = [i for i in ids if hit(B, i) and not hit(A, i)]
            loss = [i for i in ids if hit(A, i) and not hit(B, i)]
            fa, fb = sum(hit(A, i) for i in ids), sum(hit(B, i) for i in ids)
            L.append(f"| {sp} | {seed} | {fa}/{fb} | {fb - fa:+d} | {', '.join(win) or '—'} | {', '.join(loss) or '—'} |")
    L += ["", "## 回归集（400 步，含公开 100；new 误提与 base gate）", "",
          "| 留出 | 种子 | 臂 | 原读 严格/同答 | 改述 同答 | OOS new误提/base | 公开100 new误提/base |", "|---|---|---|---|---|---|---|"]
    for sp in ("S04", "S01", "S02", "S03"):
        for seed in ("1401", "1402"):
            for role, tag in (("022 F", f"022F_{sp}_{seed}_r24"), ("C250", f"C250_{sp}_{seed}_r24")):
                d = j(HERE / f"EVAL24_{tag}.json") or j(HERE / f"EVAL23_{tag}.json")
                if not d:
                    L.append(f"| {sp} | {seed} | {role} | pending | — | — | — |")
                    continue
                bs = d.get("by_set", {})
                R = rows(tag, "EVAL24_")
                def gb(name):
                    xs = [v for (i, k), v in R.items() if k == "orig" and v["set"] == name]
                    return sum(1 for x in xs if x["new"] == "confirm"), sum(1 for x in xs if x["base_gate"] == "1")
                ob, og = gb("oos50"); pb, pg = gb("public100")
                uo = bs.get("user_orig", {}); up = bs.get("user_para", {})
                L.append(f"| {sp} | {seed} | {role} | {uo.get('exact', 'NA')}/{uo.get('equiv', '—')} | "
                         f"NA/{up.get('equiv', '—')} | {ob}/50, {og} | {pb}/100, {pg} |")
    L += ["", "## 新增层梯度与位移（步骤 2 / 20）", "",
          "| 运行 | 步 | conv1 | conv2_out | conv2_in | GRU fwd | GRU bwd | GRU cols | fc | 权重位移范围 |",
          "|---|---:|---|---|---|---|---|---|---|---|"]
    for sp in ("S04", "S01", "S02", "S03"):
        for seed in ("1401", "1402"):
            p = HERE / "logs" / f"C250_{sp}_{seed}.jsonl"
            if not p.exists():
                continue
            rs = {r["step"]: r for r in (json.loads(l) for l in p.read_text(encoding="utf-8").splitlines()) if r.get("event") == "step"}
            for s in (2, 20):
                r = rs.get(s)
                if not r:
                    continue
                g = r.get("new_slice_grad", {})
                d = r.get("new_slice_disp", {})
                rng = f"{min(d.values()):.4g}–{max(d.values()):.4g}" if d else "—"
                L.append(f"| C250_{sp}_{seed} | {s} | {g.get('conv1','—')} | {g.get('conv2_out','—')} | "
                         f"{g.get('conv2_in','—')} | {g.get('gru_fwd','—')} | {g.get('gru_bwd','—')} | "
                         f"{g.get('gru_cols','—')} | {g.get('fc','—')} | {rng} |")
    L += ["", "## PC 实耗时与峰值内存", "",
          "| 运行 | steps | wall_s | peak_mem_mb | weight_sha_final |", "|---|---:|---:|---:|---|"]
    for p in sorted(HERE.glob("TRAIN24_C250_*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        L.append(f"| {d['run_id']} | {d['steps']} | {d['wall_s']} | {d.get('peak_mem_mb')} | "
                 f"`{d['weight_sha256_final'][:16]}` |")
    (HERE / "RESULTS_024.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[:20]))


if __name__ == "__main__":
    main()
