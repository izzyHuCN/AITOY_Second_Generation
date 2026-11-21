# EN-MATCH-021 报告（每一次打断都说 I am listening.）

日期：2026-11-20

## 结论

已修复。根因是控制器把“对话已开启时的可听打断”走了静默取消路径，只有从音乐且 talk off 进入的第一次打断才走 `interrupted`。021 把 music、故事/TTS 的 speaking、开场提示 opening 全部并入同一打断路径：短按一次 = 停声 + 清队列 + 取消当前 generation + 说 `I am listening.` + 自动开麦；收音中短按仍只提交；长按仍只负责开/关对话。

## 冻结与检查

- release：EN-MATCH-021
- 冻结：`transition-20261120/en-match-021/FROZEN_RUNTIME_021.json`（566 文件）
- freeze_sha256：`cd41c74707d5e9ffc39b3ba71c83ff02bc3e23b5a4982550b5c166aea7a3ece3`
- `run.ps1 -Check`：passed=true，route_checks=851，frozen_inputs=566，elapsed≈18.75s
- flags：`en_match_021_every_interrupt_notice=true`，继承 020 UI copy、019 one-press/greeting/number gate、018/017/016
- unittest：18 项全绿（新增 `test_02b_every_audible_interruption_requests_notice`）
- devices_opened=false；未做真人麦克风、儿童或 S3 验收

## 用户可见行为

1. 音乐播放中短按：停声、说 `I am listening.`、直接收音。
2. 故事播放中短按：同上；不再静默取消。
3. TTS 回复播放中短按：同上；不再静默取消。
4. 开场 `Hello! I am ready to chat.` 播放中短按：停提示、说 `I am listening.`、直接收音。
5. 收音中短按：提交本轮录音。
6. 长按：只开/关对话；关闭不自动恢复音乐。

## 边界

- 021 没改 ASR 声学模型；识别率问题仍按 A/B/C 方案由用户决定。
- 真机日志只到 10:24；021 的“故事/TTS 播放中短按”尚未在真机复测，需要用户重跑同一场景。
- `I am listening.` 播完才开麦；若用户在提示音未结束时说话，开头仍可能被截。这是既有边界，021 不改变。

## 下一步

1. 用户真机重跑：故事播放中短按、TTS 回复中短按，确认都有提示并直接收音。
2. 继续 20 轮/15 分钟稳定性与 S1-5 内容初筛。
3. 用户拍板 ASR 方案 A/B/C（见 `transition-20261120/asr-options-001/ASR_OPTIONS.md`）。
