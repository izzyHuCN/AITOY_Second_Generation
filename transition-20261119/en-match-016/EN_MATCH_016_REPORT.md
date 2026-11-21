# EN-MATCH-016 报告：节日问句不再被一句坏识别打死

日期：2026-11-19　基线：EN-MATCH-015　状态：**已冻结并验证（passed=true）**

## 一句话
上次真机 `what is craz mas` 直接答 "I do not know that yet."，现在同一句会走
`christmas.meaning.1`；而 `cross / crema / crime / mass / hen / hollow / music`
这些近音词不会被硬扭成节日。

## 改了什么（只有两个运行时文件）
| 文件 | 改动 |
| --- | --- |
| `english/holiday_dialogue.py` | 新增 `holiday_word_repair`（音素骨架 + 原位替换，仅用于匹配）；触发词匹配接受修复句；修复成功但无触发词时，问句直接进该节日 meaning 组；不在卡内 → `card.holiday_missing` |
| `english/run.ps1` | 报告前缀 `en-match-016-`，`-Check` 指向 016 验证器 |

新批次目录：`transition-20261119/en-match-016/`
（`FROZEN_RUNTIME_016.json` 565 条、`verification-tools/verify_runtime_016.py`、
`tools/make_freeze_016.py`、`eval/eval_holiday_repair.py`、`eval/result.json`、
`eval/after_match016.json`、`report-freeze-016/RESULT.json`）

## 机器证据
**节日问句（真实 HolidayDialogue，asr_final，39 条）**：16 正例全对、23 负例全不进节日答案，
`39/39`。
- `what is craz mas` / `what is cremas` / `wadees cresmas` / `wat is crez mass` /
  `w is craz mass` / `wot cras mas` / `what is craz mass` / `crisms` / `crismas` /
  `why do people celebrate craz mas` / `tell me about craz mas` /
  `what does craz mas mean` → 全部 `christmas.meaning.1`，`holiday_word_repaired=true`
- `what is holloween` / `hallowen` / `hlloween` / `tell me about hallowen` →
  `halloween.meaning.1`
- 负例：`what is a cross`、`what is the mass`、`what is a crema`、`what is a crime`、
  `what is a mask`、`what is music`、`what is a hen`、`what is hollow`、`what is a castle`、
  `tell me about school` 全部不进入 meaning；`what is a christmas tree` 仍走
  `christmas.tree.1`；`play craz mas music` 仍走音乐帮助，不被当节日问句。

**45 条旧评测回归**：请求 16/23、播错 0、负例误播 0、误确认 0 —— 与 015 完全一致。
未解决的 7 条仍是 ASR 丢字（`stary w`、`track aeion`、`track eeen` 等），要靠解码期热词偏置。

**冻结自检 `run.ps1 -Check`**：`passed=true`、`release=EN-MATCH-016`、
`frozen_inputs=565`、`route_checks=823`、`stories=61`、
`story_records_verified=20730`、`en_match_016_holiday_repair=true`、
`en_match_016_confirmation_tier=true`、`devices_opened=false`、19.2 s。
`python -m unittest checks`：21 tests OK。

## 已知边界（不影响本次验收）
1. "为什么"问句目前落在 meaning 第 1 轮而不是 why 专门那轮（内容仍在同一主题组内）。
2. 被拼坏的是修饰语而不是节日词时（如 `what is a crismas tree`）仍可能掉兜底——
   这属于"专名之外的词也被听坏"，留给解码期热词偏置。
3. 修复只做"一问一答"的入口修复，不改写 ASR 文本、不写入报告里的转写字段。

## 用户下一步（请在真机重复上次那一句）
上次失败的是第一次 `what is christmas`。这次连续说 3 次，看是否稳定进节日解释；
再说一次 `what is a cross`（应当不进入节日解释）。
