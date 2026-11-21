# EN-MATCH-015 报告 — 低置信保护与三档决策（第一档）

日期：2026-11-19　执行：主会话（用户 m00964 授权改 `english/`）
关联：`SOFTWARE_MASTER_PLAN.md` S1-3 / S1-6；`transition-20261119/software-program/asr-diagnose/ASR_DIAGNOSIS_001.md` §7–§9

## 1. 一句话

现役代码在 ASR 拼错专名时**从 11/23 解决提高到 16/23 解决**（播对 9 不变，问对 2→7），
**播放错误 0 次、负例误播 0 次、负例误确认 0 次**。改动只在 `english/media_names.py` 的模糊打分分支。

## 2. 改了什么

| 文件 | 改动 |
|---|---|
| `english/media_names.py` | 新增音节骨架 `_phon_word/_phon_key` 与 `score_title`：整串字符比 + **只在句尾对齐**的 1–4 词窗口比 + 音素全等保底；模糊分支改为三档（≥0.85 且领先 ≥0.25 → 问一个；≥0.62 且领先 ≥0.15 → 问一个或两选一；否则不认）；新增两条守卫：`track/song/story + 短词` 不再落到标题模糊（"track a tin" 不会变歌名），句尾 `later/tomorrow/tonight/yesterday` 视为推迟而非点播 |
| `english/run.ps1` | `-Check` 改指向 `transition-20261119/en-match-015/verification-tools/verify_runtime_015.py`，报告目录前缀 `en-match-015-` |

不变量（已逐条验证）：exact 别名路径未改（142 个 call_name 在 typed/asr_final 下仍直接播放）；
数字点播仍只认完整数字词；任何模糊命中都只能 `media.name_confirmation`，绝不自动播放。

## 3. 实测（真实 `HolidayDialogue`，EN-ASR-014 的 45 条冻结 fixture，`asr_final` 模式）

| 指标 | 改前 `baseline_013.json` | 改后 `after_match015.json` |
|---|---|---|
| 请求类直接播对 | 9 | **9** |
| 请求类问对（confirm→目标正确） | 2 | **7** |
| 请求类**解决**（播对+问对） | 11 / 23 | **16 / 23** |
| 请求类问错 | 0 | **0** |
| 请求类播错 | 0 | **0** |
| 请求类未解决 | 12 | 7 |
| 负例（22）误播 | 0 | **0** |
| 负例误确认 | 0 | **0** |

新增问对的典型：`play hone califonnia`、`blay home tow california`、`play hotel califonnia`、
`play honta canifuia`（未救回）、`play a fair tree`→The Fir Tree、`read the nightale`→The Nightingale、
`play de lito match grow`→The Little Match Girl。

剩余 7 条未解决：`stary w`/`story w`（story one 的信息已在 ASR 侧丢失）、`track aeion`/`track a tin`/`track eeen`（数字词被听坏）、
`play honta canifuia`（California 被听成三段）、`yes`（孤立确认词，无待确认对象）。
→ 下一杠杆是**解码期热词偏置**（M001–M081 call name + 1..100 数字词 + S001–S031 标题），继续调匹配收益已很小。

## 4. 冻结与回滚

- EN-ASR-013 的 `FROZEN_RUNTIME_013.json` **未改**，可作为"当时是什么"的历史基线；
- 新基线 `FROZEN_RUNTIME_015.json` = 013 的 565 条超集，只重算 `english/media_names.py`、`english/run.ps1` 两个哈希；
- `verify_runtime_015.py` 保留 013 的全部 565 项内容/路由/PCM 校验，追加 7 条三档断言（4 条必须"问对不播"，3 条必须"不认"）；
- 回滚：还原 `media_names.py`（013 冻结里有原哈希，可向 013 目录索取原文件比对），`run.ps1` 指回 `verify_runtime_013.py`。

## 5. 用户下一步

1. `run.ps1 -Check` 应输出 `release: EN-MATCH-015`、`passed: true`（首次跑需几分钟）。
2. 真机三句：`play hotel california` / `play the little match girl` / `what is christmas`。
   前两句若提示 "Did you mean this song/story?" → 说 `yes`；第三句必须走节日解释、不能被当成点歌。
3. 遇到"问错了对象"记下原话，这是下一档（换打分/词表偏置）的输入。
