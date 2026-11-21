# EN-MATCH-020 报告（PC demo 文案修正）

日期：2026-11-20

## 结论

020 是 019 的文案补丁，不改变设备行为。019 已实现：播放中短按一次即停止当前活动、说 I am listening.、自动进入收音；再短按提交。020 只把 PC demo 顶部提示从旧的“再短按进入对话”改成与设备一致。

## 冻结与检查

- release：EN-MATCH-020
- 冻结：transition-20261120/en-match-020/FROZEN_RUNTIME_020.json（566 文件）
- freeze_sha256：cbcf382f923bd21a64dd438ca861c1710828e97c417b4d54b3914817ca53181a
- run.ps1 -Check：passed=true，route_checks=851，frozen_inputs=566，elapsed≈22.5s
- flags：en_match_020_ui_copy=true，en_match_019_one_press_interrupt/greeting_repair/number_text_gate=true
- devices_opened=false；未做真人麦克风、儿童或 S3 验收

## 用户可见行为（继承 019）

1. 故事/音乐播放中短按一次：立即停声、清队列、取消当前 generation，说 I am listening.，随后自动开麦；不需要第二次短按。
2. 收音中短按：提交本轮录音。
3. 长按：只负责开/关对话；关闭时不自动恢复音乐。
4. hello / helo / hallo / hulo / kalo / hello buddy 等已转录变体走问候回复；how are you、what is your name 也有基本回复。
5. starry to / stary tuo 等数字头变体走 S002 故事救援；track aeion 等非数字正文仍拒绝。

## 边界

- 本次没有改 ASR 声学模型；如果真实收音被识别成完全不同的词，仍可能进入 unclear。
- I am listening. 是提示音，播完才开麦；用户若在提示音未结束时说话，开头可能被截。若真机确认这是问题，下一批再评估“边播边收”的回声风险。
- PC demo 文案已改；设备端没有屏幕，不受影响。

## 下一步

1. 用户跑 20 轮/15 分钟真机，重点验一次短按、hello、story two。
2. 用户决定 ASR 方案 A/B/C（见 transition-20261120/asr-options-001/ASR_OPTIONS.md）。
3. S1-5 内容初筛。
