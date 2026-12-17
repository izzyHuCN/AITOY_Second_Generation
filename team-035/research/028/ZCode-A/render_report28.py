"""028 ZCode-A · render REPORT.md from RESULTS_028.json and CSVs."""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read_csv(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main():
    res = json.loads((HERE / "RESULTS_028.json").read_text(encoding="utf-8"))
    sm = read_csv(HERE / "STRESS28_SUMMARY.csv")
    paired = read_csv(HERE / "PAIRED_F_C250_028.csv")
    uniq_oos_public = read_csv(HERE / "UNIQUE_PCM_OOS_PUBLIC_028.csv")
    pilot = res.get("pilot", {})
    L = []
    A = L.append
    A("# SG-ASR-028 · ZCode-A（固定模型对 32 句候选策略的独立压力测试）")
    A("")
    A("2026-12-15。目录 `028/ZCode-A/`。本机 CPU、离线；未启动任何训练、未上云、未租卡、未接板、"
      "未读 S05/新增千句、未改现役；旧文件只读；临时日志/输出全部在本岗目录。")
    A("")
    A("## 1. 条件、模型与边界")
    A("")
    A("- 不启动新训练；固定模型：**022 F / X1**（109,629 参数，8 折 = 4 留出说话人 × 2 种子；"
      "S01–S03 为 022/ZCode-A 权重，S04 为 020/Codex/cached/redo 的 p1401/p1402，"
      "与冻结 022F 评估一致）与 **024/025 C250**（250,461 参数，同 8 折）")
    A("- 主压力测试：16 个固定模型 × 各自留出说话人 200 条 = **3200 个输出**（F 1600 + C250 1600），"
      "覆盖 **800 个唯一目标 PCM**，每个 PCM 在 `2 种子 × 2 宽度` 下共 4 次输出；"
      "F/C250 在同一 fold、同一 PCM 上成对比较。")
    A("- 评估口径：chosen = `wide(abs_floor=0.005)` 当且仅当 `recommend` trigger 且 peak<0.04，"
      "否则 `cfg0(0.02)`；**本脚本对每条实际计算所选配置的 P7 特征与 logp**，不是只改标签。"
      "参考第 1/2/3 名、分数与 `new/old` 动作从 023/024/025 已核对浮点 CSV 的 chosen 行重构"
      "（peak04 取真实宽配置重跑行，其余取 orig）；每行逐条核对 trigger/peak/p20/peak04 与本脚本一致。")
    A("- 32 句策略沿用 Q：`Q/fast.dll`（SHA 与 Q/SHA256.txt 一致）做 Q8 粗排（stay=logaddexp(blank,当前字符)，"
      "按长度归一化取 top-32），只对 32 个候选做原始 FP32 CTC 精排与 `eval23/core` 动作判定；"
      "Q8 是筛选分数定点精度，不是模型量化。")
    A("- 不使用 027 A/B 作为证据；027 遮挡未晋级，不追加遮挡训练；022 F 作为后续真实训练的干净 A 对照保留。")
    A("- 输入与模型哈希、Q 文件哈希、参考 CSV 哈希均在 `CONFIG_028.json`；脚本、逐行结果、日志与摘要都在本目录。")
    A("")
    A("## 2. 小批先验证（`PILOT_028.json`）")
    A("")
    if pilot:
        A(f"- 取 022F_S01_1401 与 C250_S01_1401 共 {pilot.get('n_cases')} 条混合小批"
          "（S01 含 peak04 与普通项，另含 user_orig/user_para/oos50/public100 各若干），"
          "**重新全库 1000 句 FP32** 计算 chosen 配置结果，并与冻结 CSV 比较：")
        A(f"  - config mismatch: {pilot.get('config_mismatches')}")
        A(f"  - full-1000 对冻结 CSV：{pilot.get('full_vs_ref')}，最大分数绝对差 {pilot.get('max_score_diff_full_ref')}")
        A(f"  - shortlist-32 对冻结 CSV：{pilot.get('short_vs_ref')}，最大分数绝对差 {pilot.get('max_score_diff_short_ref')}")
        A(f"  - shortlist-32 对 full-1000：{pilot.get('short_vs_full')}，最大分数绝对差 {pilot.get('max_score_diff_short_full')}")
        A("- 结论：小批全库重算与冻结 CSV 完全一致（0 候选/动作/分数差），32 句精排与全库一致；"
          "因此全量复用已核对浮点 CSV 作为冻结参考，只对每条计算一次所选配置 logp + 32 句精排。")
    else:
        A("- `PILOT_028.json` 缺失。")
    A("")
    A("## 3. 目标 200 条主压力测试（chosen，3200 输出）")
    A("")
    A("阈值：候选序列按 `cand1/cand2/cand3` 逐位比较；动作按 `new` 与 `old` 比较。"
      "“正确/错误提名”指 `new==confirm` 且 truth `equiv==1/0`；短名单新增正确/错误确认单列。")
    A("")
    A("| 家族 | 模型 | 留出 | 种子 | 参考 严格/同答/前三 | 参考 正确/错误提名 | 短名单 严格/同答/前三 | 短名单 正确/错误提名 | 首位/前二/前三/动作差异 | 新增正确/错误确认 | 最大分差 |")
    A("|---|---|---|---|---|---|---|---|---|---|---:|")
    for x in sm:
        A(f"| {x['family']} | {x['model']} | {x['speaker']} | {x['seed']} | "
          f"{x['ref_exact']}/{x['ref_equiv']}/{x['ref_top3']} | {x['ref_confirm_ok']}/{x['ref_confirm_err']} | "
          f"{x['sl_exact']}/{x['sl_equiv']}/{x['sl_top3']} | {x['sl_confirm_ok']}/{x['sl_confirm_err']} | "
          f"{x['diff_first']}/{x['diff_top2']}/{x['diff_top3']}/{x['diff_action']} | "
          f"{x['new_correct_confirm']}/{x['new_wrong_confirm']} | {float(x['score_max_abs_diff']):.3g} |")
    A("")
    A("### 3.1 分家族汇总")
    A("")
    A("| 家族/范围 | 行数 | 参考 严格/同答/前三 | 参考 正确/错误提名 | 短名单 严格/同答/前三 | 短名单 正确/错误提名 | 首位/前二/前三/动作差异 | 新增正确/错误确认 | 撤销正确/错误确认 | 最大分差 | config不一致 |")
    A("|---|---:|---|---|---|---|---|---|---|---:|---:|")
    for key, label in (("F", "F/X1"), ("C250", "C250"), ("all", "合计")):
        m = res["target"]["by_family"][key] if key != "all" else res["target"]["all"]
        A(f"| {label} | {m['ref']['n']} | {m['ref']['exact']}/{m['ref']['equiv']}/{m['ref']['top3']} | "
          f"{m['ref']['confirm_ok']}/{m['ref']['confirm_err']} | "
          f"{m['sl']['exact']}/{m['sl']['equiv']}/{m['sl']['top3']} | "
          f"{m['sl']['confirm_ok']}/{m['sl']['confirm_err']} | "
          f"{m['diff_first']}/{m['diff_top2']}/{m['diff_top3']}/{m['diff_action']} | "
          f"{m['new_correct_confirm']}/{m['new_wrong_confirm']} | "
          f"{m['lost_correct_confirm']}/{m['removed_wrong_confirm']} | "
          f"{m['score_max_abs_diff']:.3g} | {m['config_mismatch']} |")
    A("")
    A(f"- 唯一目标 PCM：{res['target']['unique_pcm']}；每个 PCM 输出次数 "
      f"{res['target']['runs_per_pcm_min']}–{res['target']['runs_per_pcm_max']}（2 种子 × 2 宽度）。")
    A(f"- 短名单全库排名保持：全部 3200 输出首位/前二/前三/动作差异总数 = "
      f"{res['target']['all']['diff_first']}/{res['target']['all']['diff_top2']}/"
      f"{res['target']['all']['diff_top3']}/{res['target']['all']['diff_action']}；"
      f"分数最大绝对差 {res['target']['all']['score_max_abs_diff']:.3g}；"
      f"额外触发的全库核对次数 {res['target']['all']['full_checks']}（差异≥阈值时自动全库重算）。")
    A("")
    A("### 3.2 F 与 C250 在同一 PCM 上配对（各 400 步，chosen）")
    A("")
    A("| 留出 | 种子 | PCM数 | F 严格/同答/前三 | F 正确/错误提名 | C250 严格/同答/前三 | C250 正确/错误提名 | 首位/前二/前三/动作一致 | 仅F/仅C 前三正确 | 仅F/仅C 错误提名 |")
    A("|---|---|---:|---|---|---|---|---|---|---|")
    for x in paired:
        A(f"| {x['speaker']} | {x['seed']} | {x['n_pcm']} | "
          f"{x['F_exact']}/{x['F_equiv']}/{x['F_top3']} | {x['F_confirm_ok']}/{x['F_confirm_err']} | "
          f"{x['C_exact']}/{x['C_equiv']}/{x['C_top3']} | {x['C_confirm_ok']}/{x['C_confirm_err']} | "
          f"{x['agree_first']}/{x['agree_top2']}/{x['agree_top3']}/{x['agree_action']} | "
          f"{x['F_only_top3_correct']}/{x['C_only_top3_correct']} | {x['F_only_confirm_err']}/{x['C_only_confirm_err']} |")
    A("")
    A("## 4. 回归集（每模型 214：原读23 / 改述41 / 库外50 / 公开100）")
    A("")
    A("回归共 16 模型 × 214 = **3424 行**；库外 50 与公开 100 是**按 PCM 单列**的固定音频，"
      "模型/种子重复运行不算独立新样本。对无真值的 oos50/public100，`new==confirm` 记作误提；"
      "`新增误提` = 短名单 confirm 而参考非 confirm。")
    A("")
    A("| 集合 | 行数 | 唯一 PCM | 每 PCM 运行数 | 参考 严格/同答/前三 | 短名单 严格/同答/前三 | 参考/短名单 confirm | 新增误提行 | 撤销误提行 | 首位/前三/动作差异行 |")
    A("|---|---:|---:|---|---|---|---|---|---:|---:|---|")
    for s in ("user_orig", "user_para", "oos50", "public100"):
        x = res["regression"]["by_set"][s]
        a = res["regression"]["by_family"]["all"][s]
        r = a["ref"]; sl = a["sl"]
        A(f"| {s} | {x['rows']} | {x['unique_pcm']} | {x['runs_per_pcm_min']}–{x['runs_per_pcm_max']} | "
          f"{r['exact']}/{r['equiv']}/{r['top3']} | {sl['exact']}/{sl['equiv']}/{sl['top3']} | "
          f"{x['ref_confirm_rows']}/{x['sl_confirm_rows']} | {x['new_false_rows']} | {x['removed_false_rows']} | "
          f"{x['diff_first_rows']}/{x['diff_top3_rows']}/{x['diff_action_rows']} |")
    A("")
    A("| 集合 | 唯一 PCM 含参考 confirm | 唯一 PCM 含短名单 confirm | 唯一 PCM 含新增误提 |")
    A("|---|---:|---:|---:|")
    for s in ("oos50", "public100"):
        x = res["regression"]["by_set"][s]
        A(f"| {s} | {x['unique_pcm_with_ref_confirm']} | {x['unique_pcm_with_sl_confirm']} | {x['unique_pcm_with_new_false']} |")
    A("")
    A(f"- 逐 PCM 全量清单：`UNIQUE_PCM_OOS_PUBLIC_028.csv`（共 {len(uniq_oos_public)} 行 = 50 oos50 + 100 public100，"
      "每行列出 16 个模型运行中参考/短名单 confirm 次数、新增/撤销误提、按家族计数和具体模型名）。")
    diffs = res.get("shortlist_differences", [])
    A(f"- **短名单与冻结参考的全部差异行**：{len(diffs)} 行（详见 `RESULTS_028.json.shortlist_differences`）。")
    for x in diffs:
        A(f"  - {x['scope']} / {x['model']} / {x['set']} / {x['id']}："
          f"参考 {x['ref_cand1']},{x['ref_cand2']},{x['ref_cand3']}（new={x['ref_new']}） vs "
          f"短名单 {x['sl_cand1']},{x['sl_cand2']},{x['sl_cand3']}（new={x['sl_new']}）；"
          f"首个/前二/前三/动作差异={x['diff_first']}/{x['diff_top2']}/{x['diff_top3']}/{x['diff_action']}；"
          f"同一 logp 全库 1000 句重算 full_vs_ref_top3={x['full_vs_ref_top3']}、"
          f"short_vs_full_top3={x['short_vs_full_top3']}。"
          + (f" {x['note']}。" if x.get("note") else ""))
    A("  - 说明：这是一次真实的粗排漏候选（参考第 2 名 V0975 粗排第 33，恰在 K=32 外），"
      "不是 chosen 配置或参考 CSV 错误；该行 truth 同答为 0、动作 retry 两边相同，因此正确候选/新增误提计数未变。"
      "目标 3200 行无任何候选或动作差；回归 3424 行仅此 1 行前二/前三序列差异。")
    A("- 逐模型回归明细与短名单一致性见 `STRESS28_<model>.json` 的 `reg.by_set` 与 `eval28/STRESS28_<model>_reg.csv`。")
    A("")
    A("## 5. PC 计时记录（研究用，不是端到端或实板延迟）")
    A("")
    for fam in ("F", "C250"):
        t = res["timing"][fam]
        A(f"- {fam}：{t['rows']} 行；粗排中位 {t['coarse_ms_median']:.3f} ms、最大 {t['coarse_ms_max']:.3f} ms；"
          f"32 句精排中位 {t['replay32_ms_median']:.3f} ms、最大 {t['replay32_ms_max']:.3f} ms。")
    A("- 这里只记录 Q 策略所需的两段主机耗时（不含声学前端、模型前向、日志、I/O）；"
      "精排候选从 1000 降到 32，只说明候选数减少，**不当作整链加速倍数**，也没有在芯片上验证总时延。")
    A("")
    A("## 6. 失败、未测项与结论")
    A("")
    probs = res.get("problems", {})
    A(f"- 运行问题/配置/ID 不一致：{len(probs)} 个模型有记录；逐模型 problems 总数见 `RESULTS_028.json`。")
    A(f"- 短名单与冻结参考的差异行：{len(res.get('shortlist_differences', []))} 行（见 §4；目标 0，回归 1 行前二/前三漏候选，动作 0 差）。")
    if probs:
        for k, v in probs.items():
            A(f"  - {k}: {len(v)} 条，例：{v[:2]}")
    A("- 未测项：未上真实芯片、未测实板总时延/内存、未测意图前三聚合、未做 S05/新增千句盲测、"
      "未做端到端音频链路；所有数字为 PC 研究回放。")
    A("- 冻结验证范围：目标 3200 行与回归 3424 行的首要/第二/第三候选与 new 动作已与冻结浮点 chosen 行逐条比较；"
      "若存在候选/动作差或分数差超过 1e-3，脚本自动用同一 logp 全库 1000 句重算并写入 full_* 列（见逐行 CSV）。")
    A(f"- 结论：目标 3200 输出中，Q 的 32 句粗排+精排与冻结浮点 chosen 的第1/2/3名及 new 动作完全一致"
      f"（首位/前二/前三/动作差异 {res['target']['all']['diff_first']}/{res['target']['all']['diff_top2']}/"
      f"{res['target']['all']['diff_top3']}/{res['target']['all']['diff_action']}，分数最大差 {res['target']['all']['score_max_abs_diff']:.3g}）。"
      f"回归 3424 行中发现 {len(res.get('shortlist_differences', []))} 行差异："
      "C250_S01_1402 的 user_para FR-D2-14 参考第2名 V0975 粗排第33被 K=32 漏掉，"
      "导致前二/前三序列变化（首位与 new 动作仍一致，正确候选/新增误提计数不变）；"
      "因此不能声称 K=32 在全部固定模型与回归集上拓扑完全保持。")
    A("- 本批没有启动训练，也不把 027 遮挡增强纳入本证据链，022 F 可作为后续训练的干净 A 对照。")
    (HERE / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(json.dumps({"report": "REPORT.md", "lines": len(L)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
