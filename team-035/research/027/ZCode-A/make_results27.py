"""027 ZCode-A · A vs B results, paired gains/losses, phase-2 gate."""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SP_SEEDS = [("S02", "1401"), ("S02", "1402"), ("S04", "1401"), ("S04", "1402"),
            ("S01", "1401"), ("S01", "1402"), ("S03", "1401"), ("S03", "1402")]


def j(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def rows(tag):
    p = HERE / f"EVAL27_{tag}.csv"
    if not p.exists():
        return {}
    with p.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def item_metrics(rs, kind="chosen"):
    xs = [r for r in rs if r["kind"] == kind]
    return {"n": len(xs), "exact": sum(r["exact"] == "1" for r in xs),
            "equiv": sum(r["equiv"] == "1" for r in xs),
            "top3": sum(r["top3"] == "1" for r in xs),
            "conf_ok": sum(r["new"] == "confirm" and r["equiv"] == "1" for r in xs),
            "conf_err": sum(r["new"] == "confirm" and r["equiv"] == "0" for r in xs)}


def main():
    gate = {"per_person": {}, "pass_phase2": False}
    L = ["# 027 ZCode-A 结果（X1 干净 A vs 窄带遮挡增强 B；400 步，chosen peak04）", "",
         "V0001 S03 hold 以 replacement_P/K 同步替换（两臂），重算配对帧权；原 200 条评测分母全部保留。"
         "评估主口径 chosen = wide(0.005) if trigger and peak<0.04 else cfg0(0.02)，实际调用对应配置。", "",
         "## 1. 目标说话人 200 条（chosen）", "",
         "| 留出 | 种子 | 臂 | 严格V | 同答 | 前三 | 正确/错误提名 |", "|---|---|---|---:|---:|---:|---|"]
    for sp, seed in SP_SEEDS:
        for arm in ("A", "B"):
            d = j(HERE / f"EVAL27_{arm}_{sp}_{seed}.json")
            if not d:
                continue
            c = d["kinds"].get("chosen", {})
            L.append(f"| {sp} | {seed} | {arm} | {c.get('exact')} | {c.get('equiv')} | "
                     f"{c.get('top3')} | {c.get('confirm_ok')}/{c.get('confirm_err')} |")
    L += ["", "## 2. B 对 A 配对增失（chosen 同答；原裁剪同列）", "",
          "| 留出 | 种子 | A同答/B同答 | 净 | 救回 | 丢失 | A原/B原 净 |", "|---|---|---|---:|---|---|---:|"]
    for sp, seed in SP_SEEDS:
        A, B = rows(f"A_{sp}_{seed}"), rows(f"B_{sp}_{seed}")
        if not A or not B:
            continue
        ao = {r["pcm_sha256"]: r for r in A if r["kind"] == "chosen"}
        bo = {r["pcm_sha256"]: r for r in B if r["kind"] == "chosen"}
        ao2 = {r["pcm_sha256"]: r for r in A if r["kind"] == "orig"}
        bo2 = {r["pcm_sha256"]: r for r in B if r["kind"] == "orig"}
        ids = sorted(set(ao) & set(bo))
        win = [i for i in ids if bo[i]["equiv"] == "1" and ao[i]["equiv"] != "1"]
        loss = [i for i in ids if ao[i]["equiv"] == "1" and bo[i]["equiv"] != "1"]
        a_eq = sum(ao[i]["equiv"] == "1" for i in ids)
        b_eq = sum(bo[i]["equiv"] == "1" for i in ids)
        a_eq0 = sum(ao2[i]["equiv"] == "1" for i in ids)
        b_eq0 = sum(bo2[i]["equiv"] == "1" for i in ids)
        L.append(f"| {sp} | {seed} | {a_eq}/{b_eq} | {b_eq - a_eq:+d} | {len(win)} | {len(loss)} | {b_eq0 - a_eq0:+d} |")
    # gate: both seeds total B>A for each of S02,S04 and no seed-person loss >=5
    for sp in ("S02", "S04"):
        totA = totB = 0
        ok = True
        per = {}
        for seed in ("1401", "1402"):
            A, B = rows(f"A_{sp}_{seed}"), rows(f"B_{sp}_{seed}")
            if not A or not B:
                ok = False
                continue
            ao = {r["pcm_sha256"]: r for r in A if r["kind"] == "chosen"}
            bo = {r["pcm_sha256"]: r for r in B if r["kind"] == "chosen"}
            ids = sorted(set(ao) & set(bo))
            ae = sum(ao[i]["equiv"] == "1" for i in ids)
            be = sum(bo[i]["equiv"] == "1" for i in ids)
            totA += ae; totB += be
            per[seed] = {"A": ae, "B": be, "net": be - ae}
            if ae - be >= 5:
                ok = False
        gate["per_person"][sp] = {"A_total": totA, "B_total": totB, "per_seed": per, "ok": ok}
    gate["pass_phase2"] = all(v["ok"] and v["B_total"] > v["A_total"] for v in gate["per_person"].values())
    L += ["", "## 3. 阶段门槛", "",
          f"- S02: A总={gate['per_person'].get('S02',{}).get('A_total')} B总={gate['per_person'].get('S02',{}).get('B_total')}；"
          f"S04: A总={gate['per_person'].get('S04',{}).get('A_total')} B总={gate['per_person'].get('S04',{}).get('B_total')}。",
          f"- 两 seed 合计同答均超过 A 且无单人单次净退≥5：**{gate['pass_phase2']}**"
          "（True 才执行 S01/S03 完整复现）。"]
    L += ["", "## 4. 回归集（chosen，按 set 分列；原读 23 / 改述 41 / OOS 50 / 公开 100）", "",
          "| 留出 | 种子 | 臂 | 原读 严格/同答 | 改述 同答 | OOS new误提 | 公开 new误提 |", "|---|---|---|---|---|---|---|"]
    for sp, seed in SP_SEEDS:
        for arm in ("A", "B"):
            d = j(HERE / f"EVAL27_{arm}_{sp}_{seed}_reg.json")
            if not d:
                continue
            bs = d.get("by_set", {})
            uo = bs.get("user_orig", {}); up = bs.get("user_para", {})
            oo = bs.get("oos50", {}); pp = bs.get("public100", {})
            L.append(f"| {sp} | {seed} | {arm} | {uo.get('exact','NA')}/{uo.get('equiv','—')} | "
                     f"NA/{up.get('equiv','—')} | {oo.get('confirm','—')}/50 | {pp.get('confirm','—')}/100 |")
    L += ["", "## 5. 增强与训练摘要", "",
          "| 运行 | arm | aug masked/total | global RNG unchanged | replaced | frames | loss_last | wall_s |",
          "|---|---|---|---|---:|---:|---:|---:|"]
    for sp, seed in SP_SEEDS:
        for arm in ("A", "B"):
            d = j(HERE / f"TRAIN27_{arm}_{sp}_{seed}.json")
            if not d:
                continue
            au = d.get("aug_stats", {})
            L.append(f"| {arm}_{sp}_{seed} | {arm} | {au.get('masked',0)}/{au.get('total',0)} | "
                     f"{d.get('global_rng_unchanged')} | {d.get('replaced_units')} | "
                     f"{d.get('frames_total')} | {d.get('loss_last')} | {d.get('wall_s')} |")
    (HERE / "RESULTS_027.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (HERE / "GATE_027.json").write_text(json.dumps(gate, ensure_ascii=False, indent=2) + "\n",
                                        encoding="utf-8")
    print(json.dumps(gate, ensure_ascii=False))
    print("\n".join(L[:14]))


if __name__ == "__main__":
    main()
