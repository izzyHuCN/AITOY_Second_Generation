# EN-A1-029 变更计划

日期：2026-11-24
范围：只改 PC 样品的语音打断命令闭集、监听触发与 AEC 参考配对；不动内容、模型、硬件、串口、烧录。

## 1. 真实测试与独立复核暴露的问题

2026-11-23 的 57abe93f 会话：

1. 28 条 bargein 转写中 Stop 仅 stop 3 次、Continue 仅 continu 1 次通过；失败集中在 stock/stopck、contiu/contenu/ctiiu、by bye/ba ba。
2. 故事已经能在 stop 时于 generation 211 暂停，continue 失败，最后由 good bye 关闭；说明监听链路已通，问题在文本到命令的映射。

用户独立复核进一步指出：

1. 028 的 startswith 前缀把 5 条普通句误判为命令：continue the song is the name of a chapter、resume the music later、resumed yesterday、goodbye is only a word、see you tomorrow in the story。
2. stock 是明确负例，不能作为 Stop；I said bye bye 仍应为 None。
3. confirmation/fallback 回复也开了监听：sequence 142/160/178，分别对应 stories.asr_confirmation、fallback.unclear、stories.asr_confirmation。
4. AEC 两个不同采集时刻的 near 帧都配到同一段最新 far 参考（near 11/12 都配 far 4），说明参考没有按采集时间选择。

## 2. 补丁内容

### english/bargein.py

- 删除 command_from_text 里所有 startswith 前缀分派。
- _EXTRA 只保留有界白名单：Stop 收 stopck；Continue 收 contiu、contenu、ctiiu、containu、contanu、containyou、cantanio、canu、comiu、conani、canio 与 continu；Goodbye 收 bybye、byby、bbay、babay、tobye、goodby、byebye。
- Continue 仅额外接受 re.fullmatch(r'cont[a-z]{1,5}u', c)，仍拒绝 contain/content/country/can you。
- stock 不收；ba ba 不收。
- 新增 _QueuedPCM(bytes)，让每块麦克风 PCM 携带 captured_at；_input 写入 time.monotonic()。
- _run 把 captured_at 传给 _process；_cancel_echo 接收 capture_time，优先调用 sink.reference_snapshot_at(capture_time, .6)，没有该方法的测试替身回退旧 reference_snapshot(.6)。

### english/holiday_audio.py

- 新增 reference_snapshot_at(capture_time, seconds=.6)：只在 [capture_time-seconds, capture_time] 内取 24 kHz 参考块，并按时间拼接。

### english/holiday_runtime.py

- _listen 的通用回复播放路径增加 monitor_playback = decision['action']=='story'；只有 story 才在 _wait_pipeline 前后启停 voice monitor。
- confirmation、fallback 等 speak 回复不再打开麦克风监听。
- catalog_story 与 music 的显式监听保持不变。

### english/run.ps1

- -Check 指向 029 校验器，报告前缀改为 en-a1-029-。

## 3. 不变量

- stop 只在 speaking/music 且 pipeline 活跃时暂停；continue 只在已暂停时恢复；bye bye/goodbye 静默关闭，不播 TTS 告别。
- I am listening. 仍只是设备提示语，不是用户命令。
- 普通句、设备提示音不得触发命令；stock 必须 None。
- 未改变 ASR 模型、内容卡、S3 固件或任何硬件配置。

## 4. 复验

- py_compile 通过。
- 用户独立 probe 的 13 条命令正负例：command_case_failures=0。
- verify_runtime_029.py：passed=true，543 项冻结、912 条路由断言、devices_opened=false；command_exact/aec_capture_pairing/story_only_monitor 全 true。
- AEC fixture：两个采集时刻 (0.031, 0.052) 分别选择 far marker 1/2，而不是同一段最新参考。
