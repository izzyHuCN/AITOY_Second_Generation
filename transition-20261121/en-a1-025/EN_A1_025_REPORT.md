# EN-A1-025 报告：A1 语法约束 + 基本对话 + good night

## 结论

**通过。** A1 受限语法补丁已应用到现役 english/，基本对话（问候、社交、感谢、能力询问）不再全部落入 fallback.unclear；good night 现在先播 Good night! Sleep well. 再静默关闭，普通 goodbye/bye/see you 仍走通用关闭。025 冻结基线 542 项、896 条路由断言全部通过。

这不是 ASR 模型升级。A1 修的是“已经转写出来的文本如何被正确理解”，不改变声学识别率；用户自报的低识别率仍需 A2 微调、域内偏置或更强模型解决。

## 证据

| 项 | 值 |
|---|---|
| 检查入口 | english/run.ps1 -Check → transition-20261121/en-a1-025/verification-tools/verify_runtime_025.py |
| release | EN-A1-025 |
| content_version | EN-USER-TEST-011 |
| passed | true |
| frozen_inputs | 542 |
| route_checks | 896 |
| stories / named_media | 61 / 142 |
| story_records_verified | 20,730 |
| story_payload_files_identical_to_full_native_verified005 | 183 |
| normalized_music | 81 |
| real_native_story_boundary_segments | 122 |
| actual_prerecorded_ASR | go forward ten meters |
| freeze_sha256 | a5adf0f84a24487033ac88fd2f6eb2d0073374c89400927699a23fd8858fe4b7 |
| devices_opened | false |
| elapsed_s | 33.4 |
| 报告目录 | english/reports/en-a1-025-2ddd9db043914959ba3cbbe01520b043 |

三个新增 flag 均为 true：

- en_a1_025_basic_conversation=true
- en_a1_025_grammar_bounds=true
- en_a1_025_goodnight=true

## 行为变化

### 1. 基本对话

| 输入 | 现在的结果 | 说明 |
|---|---|---|
| hello / helo / hallo / hulo / kalo / hiya / heya / ello / allo / howdy | identity.hello 或 social.greeting | 不再全部 fallback.unclear |
| i love you / i like you / do you love me / can you sing | social.greeting | 闭集社交回复 |
| what can you do | social.capabilities | 回答能力范围 |
| thank you / thanks / thank you buddy | identity.thanks | 不再误当 Rock with You |
| play thank you | media.name_confirmation（Rock with You） | 点播语义仍优先 |
| w/wat/wot christmas | christmas.meaning.1 + holiday_word_repaired | 受损节日词修复 |
| what is hllowing | halloween.meaning.1 + repaired | 受损节日词修复 |
| story one hundred / story one thousand | media.number_out_of_range | 编号边界 |
| story one thousand one | fallback.unclear | 仍不猜 |

### 2. good night

- good night / goodnight / night night / good nite：对话层返回 action='goodbye'、decision='control.sleep'、goodnight=True。
- runtime 正常完成：事件 goodnight_notice_started → goodnight_notice_finished，controller 为 mode='idle', talk=False, context={}。
- 播放中短按取消：事件追加 goodnight_notice_cancelled，controller 恢复 mode='listening', talk=True，不关机。
- goodbye / bye / see you / go to sleep：仍走通用 Goodbye! Talk to you next time.，无 goodnight 标记。
- stop：action='stop'，不关机。

### 3. A1 离线检查

transition-20261121/a1-grammar-001/work/a1_verify.json：44/44 通过，devices_opened=false。该检查针对 A1 隔离副本；应用后的现役代码由 025 全量检查覆盖。

## 产物与哈希

| 文件 | 字节 | SHA256 |
|---|---:|---|
| english/holiday_dialogue.py | 41,599 | A09DCDD240CFF2C40ADF8342C0AD6CBEBC9749745B4B326BDF45768DC2F356DD |
| english/holiday_runtime.py | 16,514 | 14131141436E18A440D7724E96513E9F84443AE40E69DF4FDBD5EC15326B6CEC |
| english/hotword_spot.py | 11,170 | 98B512C570D0BD7E9668FAA61E4311D12A8680BEF58B78F053EB5968157688F0 |
| english/media_names.py | 13,958 | 8D8E0B10952CDA019C9580E70B5BCADF59C452D72AC48B548DE915A41DCBE76F |
| english/router.py | 9,694 | 812A79DA370D740972E9AC83515152AEA1146F5F26AED9C7AD78A8D441A923C5 |
| english/run.ps1 | 2,426 | F43943120122920678AE0C000C3BA3DC30AA1C571DFACA1E60B96CCFC6B93083 |
| FROZEN_RUNTIME_025.json | 109,699 | A5ADF0F84A24487033AC88FD2F6EB2D0073374C89400927699A23FD8858FE4B7 |
| verification-tools/verify_runtime_025.py | 29,563 | 679FBC2FEF9C685957E7381C43ECFB2F345952F58D3014D3134320EC126FBB5F |
| en_a1_025.patch | 16,226 | D13B6E023C7543E521E5FC8BEEC5C4807C641B75C9969E1A135CA55E55E28F92 |
| transition-20261121/a1-grammar-001/work/a1_verify.json | 4,807 | AD1EA6C12CF33847C6B0ED7B7842B293173C9FB2198E808D5D0E92B058D5BE9B |

## 失败与修正

第一次运行 025 检查失败：

    AssertionError: A1 greeting did not reach a social reply: hello

原因是测试断言假定 hello 必须命中 social.greeting，而实际运行时返回 identity.hello（这是正确的身份问候）。已把生成器断言改为接受 social.greeting 或 identity.hello，重新生成 verifier 后通过。**这是测试断言错误，不是运行时缺陷。**

## 边界

- 未开麦克风/声卡/串口/烧录，未做 S3 实板、真实 TTS 首句延迟、儿童听审。
- 未做 20 轮真人、15 分钟实播、1 小时反复切换。
- 未替换 ASR 模型；A2 微调的 int8 仍在等 3.1 板实测 RTF/内存/发热。
- 未改内容、BGM、故事、音频资源。

## 下一步

1. 用户在电脑样品上做一轮真实语音回归，重点听 hello / thank you / good night 是否按预期。
2. 按用户节奏做 20 轮/15 分钟真机与 S1-5 内容初筛。
3. 3.1 板到货后实测 int8 RTF/内存/发热，再决定替换现役 ASR。
