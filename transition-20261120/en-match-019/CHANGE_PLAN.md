# EN-MATCH-019 变更计划（2026-11-20）

## 起点

EN-MATCH-018 已冻结。用户在 2026-11-20 09:29 的真机会话
`english/output/asr-captures/7db1037f72584905bc30738f009c1e66` 暴露三项体验问题：

1. `hello` 被 ASR 转成 `helo/hallo/hulo/kalo` 后一律回 `fallback.unclear`，最基本的问候无法完成。
2. 播放中短按一次只停止播放并说 "I am listening."，必须再按一次才开麦；用户要求一次短按完成“停止 + 提示 + 收音”。
3. `starry to` 已进入数字目录救援路径，但 `story two` 与 `story ten` 声学分数过近，margin 门限拒绝了正确候选。

## 范围

只改英文二代运行时与验收脚本；不改内容库、不动 018 历史冻结件、不烧录、不开麦克风/声卡。

| 文件 | 改动 |
|---|---|
| `english/holiday_controls.py` | 播放中 `TalkShort` 一次完成取消 + `talk=True` + `mode='interrupted'` + `listen` |
| `english/holiday_runtime.py` | `intent=='interrupt'` 播完 `I am listening.` 后，若 `controller.talk` 仍为真则直接 `_listen`，不播 Hello 提示 |
| `english/holiday_dialogue.py` | 新增 `social_reply` 与受控问候变体（helo/hallo/hulo/kalo 等），只在整句问候且基础路由为 unknown 时生效 |
| `english/hotword_spot.py` | 数字候选增加正文相似度门限 `NUMBER_MIN_BODY=.55`、长度比门限 `.60`；只有一个可信文本候选时不再被零 margin 拒绝 |
| `english/holiday_checks.py` | 更新长按阈值测试为 `LONG_PRESS_MS=600`；新增一次短按、问候修复、数字正文门限断言 |
| `english/run.ps1` | `-Check` 指向 019 verifier |
| `transition-20261120/en-match-019/` | 新基线、verifier、变更计划与报告 |

## 验收

- `python -B -X utf8 -m unittest holiday_checks -v`：17 项通过。
- `run.ps1 -Check`：通过；566 个冻结文件、851 次路由检查；`freeze_sha256=2e23a0a7…`（以最终报告为准）。
- 未开物理设备；`devices_opened=false`、`new_human_microphone_ASR_quality_tested=false`。

## 不在本轮

- 不更换 ASR 模型；ASR 替代方案另行给用户决策。
- 不宣称 6–9 岁儿童真机体验通过；仍需用户启动 20 轮/15 分钟真机。
