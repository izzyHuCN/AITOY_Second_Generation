# EN-A1-027 报告：A1b 受损节日词确认 + PC 语音打断原型

## 结论

**通过（离线/逻辑层）。** 2026-11-22 的 027 检查在官方入口 `english\run.ps1 -Check` 下 `passed=true`：543 项冻结输入、912 条路由断言、61 篇故事、142 个命名媒体全部一致；新增的 `en_a1_027_a1b_repair=true`、`en_a1_027_bargein=true`。未打开麦克风/声卡/串口，未烧录。

本批做了两件事：

1. **A1b**：受损节日词从“只检查句尾”改为全句有界扫描；故事请求命中修复时先确认，再按 proposed holiday 选故事；短词/近似词不误修。
2. **PC barge-in 原型**：播放中可说停、继续、告别；停是当前 PCM 位置暂停，继续从原位置恢复，告别关闭对话与 BGM 全部通道且不播 TTS 告别。S3 路径未改，不能把 PC 原型当成端侧通过。

## 证据

| 项 | 值 |
|---|---|
| 检查入口 | english/run.ps1 -Check → transition-20261121/en-a1-027/verification-tools/verify_runtime_027.py |
| release | EN-A1-027 |
| content_version | EN-USER-TEST-011 |
| passed | true |
| frozen_inputs | 543 |
| route_checks | 912 |
| stories / named_media | 61 / 142 |
| story_records_verified | 20,730 |
| normalized_music | 81 |
| freeze_sha256 | 21e680dca735ea85920f9e93898754330c997d977d29366f48ecf1593d70d908 |
| devices_opened | false |
| elapsed_s | 24.937 |
| 报告目录 | english/reports/en-a1-027-e2399a8290d84e2ca159fd8c487443ee |

025 的 basic_conversation/grammar_bounds/goodnight、026 的 hello_variants 仍为 true；016–024 的既有 flag 也全部保留 true。

## A1b 行为

| 输入 | 结果 | 说明 |
|---|---|---|
| tell me a chrestmas story | stories.asr_confirmation，proposed_holiday=christmas | 修复后先问 yes/no |
| tell me a creasm my story | stories.asr_confirmation，proposed_holiday=christmas | 允许 story 上下文漏尾 s |
| yes | action=story，state.holiday=christmas | 选择 proposed holiday |
| what is the cresmas | christmas.meaning.1，holiday_word_repaired=true | 全句修复 |
| tell me a crema story / crime story / cross story | 不确认、不标记修复 | 3 字符近似词不误修 |
| tell me a christmas story | action=story，直接播放 | 完整节日词仍走既有路径 |

上一轮 13 条真机 wav 的离线重放中，0008 `te me a chrestmas story` 与 0009 `tell me a creasm my story` 均从 fallback.unclear 变为确认；0005 `as i give` 仍 unclear。该重放只验证文本层，不改变 ASR 声学。

## Barge-in 行为

| 输入/动作 | 结果 |
|---|---|
| stop / please stop | 播放停在当前 PCM 位置，pipeline 保持存活 |
| continue / please continue | 从同一 PCM 位置恢复 |
| bye bye / goodbye / see you / good night | generation+1、talk=False、mode=idle、pipeline.cancel、sink.flush、dialogue.clear，voice_closed(all_channels_closed=True,spoken_goodbye=False) |
| I am listening. | 不匹配任何命令 |
| 播放中按键 | 先停 monitor，再走既有短按/长按逻辑 |
| story/music 结束或进入 listening | 停 monitor，避免和主麦克风抢设备 |

实现边界：PC 端用独立 16k/320 输入流 + pyaec 做 AEC；AEC 构造失败会降级为无 AEC 并继续监控，不因 AEC 不可用而杀死 barge-in。阈值沿用 runtime 的 threshold，输入设备沿用 runtime 的 input_device。

## 修复记录

第一次 027 全量检查失败：

`AssertionError('A1b story confirmation did not select the proposed holiday: tell me a chrestmas story')`

调试打印显示：确认提示正常，但 yes 返回 `stories.exhausted`。根因是 verifier 复用了前面测试已经“听过”的 dialogue 对象，而 `dialogue.clear()` 按设计不清 `used` 故事集合；不是运行时缺陷。修正方式是在 verifier 的 A1b 块前清 `dialogue.used`，重新生成 verifier 后全绿。

另在打包前把 AEC 构造包进 try/except：AEC 库存在但初始化失败时只降级，不终止 monitor；并把 runtime 的 input_device/threshold 传给 monitor。改动后重建冻结，哈希更新为 21e680…

## 产物与哈希

| 文件 | 字节 | SHA256 |
|---|---:|---|
| english/bargein.py | 6,196 | 91321E32F34D2E63BD773535C96486B3705ED2797AC7946EEDE05B44E5AC716F |
| english/holiday_app.py | 8,306 | 0BCB46C3E826E3BAD422C5964F088D5FD1818F145641D779C37FD5061E30C222 |
| english/holiday_audio.py | 8,537 | 965679DC7842C98C8BD0AA1591211F7978C69DCDDC97CA84E324340CFB242B53 |
| english/holiday_dialogue.py | 43,375 | 0E27A1FF62E67EFF5E6F7363876FF15E097E4A2FC67658B2549569A8E6CB4093 |
| english/holiday_runtime.py | 18,927 | 28F032DB2626BB16C845D704D02735352607367DA3F51B763B367CA11C962A48 |
| english/run.ps1 | 2,426 | 291EAA82D42C0D054324CF4B04519472DB8C982981262AB950CBD2FFAFC901F7 |
| FROZEN_RUNTIME_027.json | 110,534 | 21E680DCA735EA85920F9E93898754330C997D977D29366F48ECF1593D70D908 |
| verification-tools/verify_runtime_027.py | 35,424 | 51E536B9952B49E2376BC7770D97A9750B1E60708C3AC97F87944ABC98439D02 |
| en_a1_027.patch | 32,478 | 71189E5ADA6C8E821ECA5D36E2D586A03D94F6599CD3FD7B5569D6F22CE5F6F6 |
| tools/make_freeze_027.py | 2,530 | D1538EA5CCDBEA4840D32FD8F34F5BE77D1887661090D2465D29154F1F3D3E77 |
| tools/make_verifier_027.py | 5,707 | 86C2F8C494F8F8D3EAFB5BB72FDEF9E18F635D969F7F5CCF6F35E4419A49ACD7 |
| reports/.../RESULT.json | 1,691 | 0E9C40307CB307957B666B13621A972A720A2EE27C136CED3EB9BFC2EB11B7A0 |

补丁校验：LF、无 BOM；在 `HEAD=aeeda07` 的独立 worktree 中 `git apply --check` 与实际应用均通过，六个 Python 文件 py_compile 通过。

## 边界

- 未做真人麦克风复测；AEC 抑制、450 RMS 阈值、stop/continue 的听感位置、bye bye 误触发率均未在真实外放+麦克风上验证。
- 未做 S3 实板、串口、烧录；S3 仍没有 barge-in/AEC 实现。
- 未做 20 轮/15 分钟、儿童听审、1 小时反复切换。
- 未替换 ASR 模型；现役仍是 int4 基线；A2 的 int8 等待 3.1 板实测。
- A1b 扫描仍是 1/2/3 token 的有界近似，没有新增真人长句集。

## 下一步

1. 用户按一张新测试卡在电脑样品上实测：播放中说 stop / continue / bye bye；每项至少 3 次，并记录是否误触发。
2. 如果 AEC 抑制不够，先调阈值/参考长度，再考虑更强的 PC AEC；不要在未实测前宣称“可打断”。
3. 按用户节奏做 20 轮/15 分钟真机与 S1-5；3.1 板到后测 int8 RTF/内存/发热。
4. 本批代码与文档提交 GitHub 私有仓，保留 026 历史基线。
