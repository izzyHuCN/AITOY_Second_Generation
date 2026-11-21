# EN-MATCH-017 变更计划（声学二次意见 / 解码期热词定位）

日期：2026-11-19
批次目录：`transition-20261119/en-match-017/`
上游：EN-MATCH-016（`FROZEN_RUNTIME_016.json`，565 项）→ 本批次 566 项
触发：用户 m01241「可以执行下一步，测试结果完美」；SOFTWARE_MASTER_PLAN S1-6 第二档

## 1. 范围（做什么）

1. 新增 `english/hotword_spot.py`：在**已有** `host_score_phrase`（同一份最近 ASR logits 上的 CTC 短语分）之上做二次意见，只在**已经失败**的决策上发起，且只产出 `media.name_confirmation`（问一句，绝不自动播）。
2. `english/engines.py` 增加 `score_phrase(text)` 绑定（`host_score_phrase` 的 Python 侧封装，持锁）。
3. `english/holiday_dialogue.py` 增加公有 `ask_media(item, original)`。
4. `english/holiday_runtime.py` 在 `dialogue.route(...)` 之后接 `hotword_spot.rescue(...)`。
5. 冻结 017 + 验证器 + 16 条真实录音评测 + 22 条守卫用例。

## 2. 不做什么（边界）

- 不改 ASR 解码器、不改模型、不改词表（`host_asr` 的 greedy 输出保持原样；救援只在决策层发生）。
- 不自动播放：任何救援结果都必须说 "Did you mean ...? Please say yes or no."。
- 不改 `router.py` / `media_names.py` 的既有打分（015 已冻结）。
- 不动 vendor 原件、不重编 DLL（`build.py` 仅产 legacy DLL，现役 compiled profile 无法由本机重建）。
- 不改 013/014/015/016 的冻结清单（历史基线只读）。

## 3. 验收（必须同时满足）

| 项 | 口径 | 结果 |
|---|---|---|
| A 真实音频可救 | `utterance_0001`(`stary w`)、`0002`(`story w`) 由 reject 变 confirm S001 | 通过 |
| B 证据不足不救 | `0005`(`track aeion`)、`0006`(`track a tin`) 保持 reject | 通过 |
| C 无回归 | 其余 13 条决策逐条不变；45 条 fixture 与 016 一致（resolved 16、播错 0、负例误播 0） | 通过 |
| D 守卫 | 22 条守卫用例（否定/推迟/疑问/转述/非请求/已解决）在"乐观打分器"下 **全部不救援** | 22/22 |
| E 冻结自检 | `run.ps1 -Check` `passed=true`、`frozen_inputs=566`、`route_checks=830` | 通过 |

## 4. 回滚

- 单点回滚：`run.ps1` 的报告前缀与 `-Check` 指回 016 验证器，`holiday_runtime.py` 删掉 `hotword_spot.rescue` 两行 → 行为退回 EN-MATCH-016（`FROZEN_RUNTIME_016.json` 完好）。
- 文件级回滚：`hotword_spot.py` 删掉即可（其余文件改动均为增量，不改变原逻辑）。
- 不做 `git revert`：本工作区无 git 管理，回滚以冻结清单为准。
