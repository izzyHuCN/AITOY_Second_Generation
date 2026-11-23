# EN-A1-029 报告：命令闭集、仅故事监听与 AEC 采集时间配对

日期：2026-11-24
状态：代码与冻结校验完成；真实麦克风复测尚未进行。

## 1. 本次改了什么

### 1.1 命令匹配从“前缀”收紧为闭集

57abe93f 会话中 Stop 只有 stop 3 次、Continue 只有 continu 1 次通过；stock/stopck、contiu/contenu/ctiiu、by bye/ba ba 都失败。028 为救回这些变体加入 startswith，结果又让普通句误执行。029 的做法：

- 删除全部 startswith。
- Stop：stop 等既有短语 + stopck；不收 stock。
- Continue：既有短语 + continu/contiu/contenu/ctiiu 及已观察到的有限变体；再加有界正则 ^cont[a-z]{1,5}u$。
- Goodbye：既有短语 + bybye/byby/bbay/babay/tobye/goodby/byebye；不收 ba ba。
- contain、country、can you、resume the music later、resumed yesterday、goodbye is only a word、see you tomorrow in the story、I said bye bye 全部 None。

结果不是“识别更聪明”，而是把可执行面收回到可审计的有限集合；新转写仍只能按真实日志补白名单。

### 1.2 只有故事回复启监听

旧代码在 _listen 的通用 segments 分支无条件 _start_bargein，因此 stories.asr_confirmation 和 fallback.unclear 的提示音结束后也开了麦克风。029 增加：

    monitor_playback = decision['action'] == 'story'
    if monitor_playback: self._start_bargein(g)
    try: self._wait_pipeline(g)
    finally:
        if monitor_playback: self._stop_bargein()

音乐与 catalog_story 的显式监听不变；它们本来就是播放中的合法打断入口。

### 1.3 AEC 参考按采集时间取

旧 DeviceSink.reference_snapshot 永远返回最新 0.6 秒，两个不同时刻的麦克风帧因此配到同一段 far。029：

- DeviceSink.reference_snapshot_at(capture_time, seconds=.6) 只取时间戳落在 [capture_time-seconds, capture_time] 的参考块。
- BargeInMonitor._input 把每块 PCM 包成带 captured_at 的 _QueuedPCM；_run 把时间传入 _process；_cancel_echo 用它取对应参考。
- 没有 reference_snapshot_at 的旧测试替身自动回退旧接口，027/028 冻结校验仍兼容。

## 2. 验证证据

| 项 | 结果 |
|---|---|
| py_compile（bargein、holiday_audio、holiday_runtime） | 通过 |
| 用户独立 probe | command_case_failures=0（13 条正负例） |
| run.ps1 -Check | passed=true |
| 冻结项 | 543 |
| route_checks | 912 |
| freeze_sha256 | 2bf3cb640a1176c48d67b4f9bd027ebfa460b77266d5cccb977da94c0d7a8fb1 |
| devices_opened | false |
| 新 flag | en_a1_029_command_exact / aec_capture_pairing / story_only_monitor 全 true |
| AEC fixture | capture 0.031/0.052 → far marker 1/2，不再同为最新 4 |

官方报告目录：english/reports/en-a1-029-2a581e991b634a9c85343675d78a9472/

## 3. 产物哈希

| 文件 | 字节 | SHA256 |
|---|---:|---|
| english/bargein.py | 7,716 | 5381ff0743a2423612102a2410e4350395087f92904f458880d54f2a61460b79 |
| english/holiday_audio.py | 9,419 | f5545417b4a58e3aea434fbe25f063ab03380da35e518716dc72d279147e5184 |
| english/holiday_runtime.py | 20,077 | cada0a2ee5fd649a5a16a9e2064779c2430ed3ef5eadb22e39cadc4293c18d9e |
| english/run.ps1 | 2,426 | b702d5cd18c68699aecd7df68973e22f1d6e3208486622e0009ee834550fd4d3 |
| FROZEN_RUNTIME_029.json | 110,675 | 2bf3cb640a1176c48d67b4f9bd027ebfa460b77266d5cccb977da94c0d7a8fb1 |
| verify_runtime_029.py | 42,711 | e17af89611bee61390448717ab37d3e540d54fa877772fa591bbc014065e199b |
| en_a1_029.patch | 7,435 | fe288bf56741682314a9b535d1fb44376f217c57fd1c824ee2a00348b3524e3c |

## 4. 未验证与风险

- 尚未重新打开真实麦克风；stop/continue/byebye 的实际声学识别率、音乐与故事中的打断、误触发、AEC 质量、阈值 450 都未在本轮验证。不能把 13 条文本用例当作声学通过。
- AEC 参考按“写入回调时间 ≤ 采集时间”选择，未显式减掉声卡输出延迟；真实 AEC 仍可能因设备延迟窗口偏一帧。后续应保存 bargein 原始音频与对应参考块，做离线对齐。
- 用户独立 probe 的 reference_probe 仍是旧调用方式（取出队列后不传 captured_at），所以它本身不会展示 029 的新配对；029 的冻结校验器直接传 capture_time 验证。
- 有限白名单仍可能漏掉下一轮新转写；继续保留 bargein_asr 日志，不扩大开放匹配。
- PC 原型不代表 S3；ESP-SR AEC/MultiNet 仍需板到后单独验证。

## 5. 复测卡（建议）

1. 音乐播放中先说 stop，确认暂停；再说 continue，确认从暂停处继续。
2. 再说一次 stop，随后说 bye bye，确认音乐和对话都关闭且没有 TTS 告别。
3. 长按 Talk 打开，说 hello / what can you do，确认普通回复结束后不再自动开麦。
4. 点播一个故事，故事播放中说 stop，确认暂停；再说 continue，确认识别并继续；最后说 goodbye。
5. 在音乐/故事播放中检查控制台是否出现 bargein_started、bargein_asr、voice_command、voice_closed；失败时记录转写原样。
6. 用普通句（continue the song is the name of a chapter / goodbye is only a word）确认不误执行。
