# EN-MATCH-015 — 低置信保护 + 三档决策（第一档）

日期：2026-11-19　状态：实施中（S1-3 / S1-6 第一档）
依据：`SOFTWARE_MASTER_PLAN.md` S1；`transition-20261119/software-program/asr-diagnose/ASR_DIAGNOSIS_001.md` §7–§9
授权：用户 m00964「1、你改 2、按你的建议来」→ 主会话获得 `english/` 写权限

## 1. 为什么改

现役匹配层对 ASR 拼写零容忍：`media_names.py` 只认模糊 ≥0.88 的**整串**字面比，
`router.py` 只认词集 Jaccard ≥0.8。真人录音实测（26 条）显示 California 有五种拼法、
Christmas 有八种，转写差一个字母即 0 命中，于是"十句成一句"。

端到端实测（真实 `HolidayDialogue`，45 条 EN-ASR-014 冻结 fixture，asr_final 模式）：

| 指标 | 改前（baseline_013.json） |
|---|---|
| 请求类（23）直接播对 | 9 |
| 请求类问对（confirm） | 2 |
| 请求类未解决（reject） | 12 |
| 请求类播错 | 0 |
| 负例（22）误播 | 0 |

## 2. 改什么（第一档：只提高"问得对"，不提高"自动播"）

**`english/media_names.py`** —— 唯一改动的运行时代码：

1. 新增 `_phon_word/_phon_key/score_title`：音节骨架（ph→f、ck→k、th→t、c→k、去元音）+ 整串字符比 + 末尾 1–4 词窗口比；音素键相同给 `0.55+0.45×比例` 的保底。
2. `lookup()` 的候选打分从"整串 ≥0.88、差值 <0.06"改为三档：
   - best ≥0.85 且领先 ≥0.25 → `confirm`（问一个是的/不是）
   - best ≥0.62 且领先 ≥0.15 → 若第二名差 <0.10 给 `choice`（两选一），否则 `confirm`
   - 其余 → 沿用原来的 `unknown_music` / `None`
3. **exact 别名路径不变**；**数字类不改**（`catalog_number` 仍只认完整数字词，防止 "a tin"→"ten" 这类误播）。
4. 任何模糊命中都只能要求确认，绝不自动播放——这是"低置信保护"的硬约束。

## 3. 不做什么

- 不改 `router.py` 语义、不改节日对话、不改内容/卡片、不改 `run.ps1`。
- 不改 EN-ASR-013 的冻结文件 `FROZEN_RUNTIME_013.json`（历史批次保持原样，便于回溯"当时是什么"）。
- 不引入端侧代码；不改评测 fixture（考试卷保持 014 冻结的 45 条）。

## 4. 验收

- `eval_end_to_end.py`（本目录）真实跑 45 条：要求 **播错 = 0、负例误播 = 0**，且 resolved（播对+问对）≥ baseline。
- 新增 `FROZEN_RUNTIME_015.json` + `verification-tools/verify_runtime_015.py`：文件哈希 + 6 条代表性 ASR 拼写的三档断言（不自动播 + 提出的目标正确）。
- 原有 `checks.py` 21 个 unittest 与 `run.ps1 -Check` 的 565 项内容校验语义不变；013 冻结文件不动，015 冻结是它的超集替换。
- 用户真机三句：`play hotel california` / `play the little match girl` / `what is christmas`。

## 5. 回滚

`media_names.py` 单文件；回滚 = 用 015 冻结里记录的改前副本或 `git`/备份文件还原，重启 `run.ps1` 即可。
