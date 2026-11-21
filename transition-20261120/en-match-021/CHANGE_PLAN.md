# EN-MATCH-021 变更计划（每一次打断都说 I am listening.）

日期：2026-11-20

## 目标

10:23–10:24 真机日志暴露一个体验缺口：音乐播放中第一次短按成功说了 `I am listening.`，但故事播放中、TTS 回复播放中的后续短按只取消音频并直接开麦，没有提示。用户要求“每一次打断它都能说 I am listening”。

根因在 `english/holiday_controls.py`：`TalkShort and self.talk` 的非 listening 分支只执行 `_cancel(); mode='listening'; return effects+['listen']`，没有进入 `mode='interrupted'`；runtime 只对 `mode='interrupted'` 发 `intent='interrupt'`，因此不会调用 `_interrupt_notice()`。

## 变更文件

| 文件 | 改动 |
|---|---|
| english/holiday_controls.py | 统一短按的“可听打断”路径：music / speaking / opening 播放中短按，或 talk off 时 interrupting / interrupted，均设 `mode='interrupted'`，由 runtime 统一说提示；listening 短按仍提交；processing 等无音频取消仍直接回 listening。 |
| english/holiday_runtime.py | ready 的按键说明从 “during music” 改为 “stop any activity”，与实现一致。 |
| english/holiday_checks.py | 新增 `test_02b_every_audible_interruption_requests_notice`，覆盖 music / speaking / opening 与 processing。 |
| english/run.ps1 | `-Check` 指向 en-match-021 verifier 与报告前缀。 |

## 不改

- 不改 ASR 声学模型、内容、音频、TF 布局；
- 不改 018/019/020 的历史冻结件；
- 未开麦克风、声卡、串口，未烧录。

## 验收

- 021 verifier 断言 music(talk off) / music(talk on) / speaking / opening 四组都进入 `mode='interrupted'` 且请求 listen；
- 断言 listening 短按仍提交，processing 短按不冒充提示；
- 18 项 unittest 全绿；`run.ps1 -Check` 必须 passed=true。
