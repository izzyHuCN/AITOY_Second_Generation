# EN-A1-026 报告：重复字母 hello 变体修复

## 结论

**通过。** 2026-11-21 23:15 电脑样品真实语音回归里，4 次 hello 有 2 次被 ASR 写成 helllo，随后落入 fallback.unclear；026 把重复字母的整句问候纳入既有 damaged-ASR 修复路径。025 的 542 项冻结、896 条既有路由断言与 026 新增的 8 条断言全部通过，route_checks=904。

这不是 ASR 模型升级。026 只修“已经转写出来的文本如何被正确理解”，不改变声学识别率；helllo 的声学录音本身正常（1.86s、RMS -25.0 dBFS、峰值 12557、削波 0），不是麦克风电平问题。

## 证据

| 项 | 值 |
|---|---|
| 检查入口 | english/run.ps1 -Check → transition-20261121/en-a1-026/verification-tools/verify_runtime_026.py |
| release | EN-A1-026 |
| content_version | EN-USER-TEST-011 |
| passed | true |
| frozen_inputs | 542 |
| route_checks | 904 |
| stories / named_media | 61 / 142 |
| story_records_verified | 20,730 |
| normalized_music | 81 |
| freeze_sha256 | 4dc9978a9040ffa273619e5548810f460e3234a350c4dc0e8f1e35024daf282f |
| devices_opened | false |
| elapsed_s | 31.735 |
| 报告目录 | english/reports/en-a1-026-9988c87575e3485b996eb5329296b5ef |

新增 flag：en_a1_026_hello_variants=true。025 的 en_a1_025_basic_conversation、en_a1_025_grammar_bounds、en_a1_025_goodnight 仍为 true。

## 行为变化

| 输入 | 结果 | 说明 |
|---|---|---|
| helllo / helloo / hellllo / helllo buddy | social.greeting | 重复 l/o 的整句问候 |
| hello / helo / hallo / hulo / hullo / hellow / kalo | social.greeting 或 identity.hello | 025 既有闭集 |
| hello there | fallback.unclear | 不是整句问候，不吞命令 |
| help | everyday.help | 保持普通求助 |
| hell / yellow | fallback.unclear | 不误命中 |

真实回归中的 8 次收音分布：5 次单句正确；2 次 helllo 因本缺陷失败；1 次 5.22s 多段语音合并为一句（不属于本补丁范围）。按键链路已另行验证：播放中短按一次 Talk 即 interrupted + “I am listening.” + 直接收音；长按关闭正常。

## 产物与哈希

| 文件 | 字节 | SHA256 |
|---|---:|---|
| english/holiday_dialogue.py | 41,595 | 78930CF4D5F87BFF42789A9BC9022118A3AB14CB535FEA515DDD802F8DA235BF |
| english/run.ps1 | 2,426 | 8A1DADE906D0FED49BCA8AF632E4F97B15337255F315AAA2EE6599B177F57783 |
| FROZEN_RUNTIME_026.json | 109,740 | 4DC9978A9040FFA273619E5548810F460E3234A350C4DC0E8F1E35024DAF282F |
| verification-tools/verify_runtime_026.py | 30,591 | 7CFD566D60E6E0B522593CAE39B0638BF3859EC9EF2A74216D585319A23F2B0D |
| en_a1_026.patch | 1,682 | 3F3352D8035F8CA09BDAC6A90452ED7A260D4A6985A4C7057348E21B85077097 |
| tools/make_freeze_026.py | 2,061 | 316439ED7A4E732F63E13B29244B8C2E576EF1E03696FC34A612D334B8E60BDF |
| tools/make_verifier_026.py | 2,095 | E0026F1FC3A78A529D25D1565FA19F702B0EC080DA6B983B4323DAB6652CD997 |
| reports/.../RESULT.json | 1,628 | 8F7F2ABAC5C4E114E4BF3E19D68BC3FF8CC26B61455223987310494FAA901B72 |

## 失败与修正

无。第一次 026 检查即通过；git apply --check --reverse 也通过。此前的 025 检查第一次失败是测试断言假定 hello 必须 social.greeting，实际 identity.hello，属于断言错误，已在 025 修正，不是运行时缺陷。

## 边界

- 未开麦克风/声卡/串口/烧录，未做 S3 实板、真实 TTS 首句延迟、儿童听审。
- 未做 20 轮真人、15 分钟实播、1 小时反复切换。
- 未替换 ASR 模型；A2 微调的 int8 仍在等 3.1 板实测 RTF/内存/发热。
- 5.22s 多段语音未切分未在本批处理，留待单独评估 VAD 停顿策略。

## 下一步

1. 用户按同一张卡再测 3 次 hello（可故意拖长成 helllo/helloo），确认直接进问候。
2. 按用户节奏做 20 轮/15 分钟真机与 S1-5 内容初筛。
3. 3.1 板到货后实测 int8 RTF/内存/发热，再决定替换现役 ASR。
