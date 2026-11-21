# EN-HOLIDAY-002 对话开关语音提醒

用户在真实双键试用后要求开启问候、关闭告别，认可一秒长按。本批只增加模式语音反馈，不更改ASR模型、nano权重、长按消抖规则或检索别名，不把用户转写错误自动替换成原话。

## 行为与实现

- TalkLong开启：取消并等待旧资源释放，实际nano播报Hello! I am ready to chat.，等待输出drain后才打开麦克风。
- TalkLong关闭：先取消原录放，再实际nano播报Goodbye! Talk to you next time.，排空后idle，保持关闭。明确语音goodbye复用关闭告别。
- 提示走原三槽固定PCM生产/消费链路。每次新长按仍由既有generation取消；快速开关、短按中断开启提示、切音乐不复活过时提示，不自动恢复音乐。
- 新状态opening/closing，日志talk_notice_started/finished/cancelled包含实际正文、role和generation。关闭提示故障仍保持关闭；开启故障转error等待显式重试，不热重试。
- common/system/talk_prompts.json及两种EN-HOLIDAY-002卡包携带实际G2P/合成预检段；同一en_us_e12nano，原生DLL及模型哈希不变。运行时实际合成，未用预录提示替代TTS。

## 验证

新11项检查通过：问候先于收音、关闭告别不再开麦、开启期间再关闭、快速开关最后操作优先、短按/切音乐取消、长按松开不重复、goodbye路径、开/关提示故障、实际nano固定槽合成。提示实际总时长含100ms句间停顿：开启3.144秒、关闭3.293333秒，未使用声卡。

隔离-I进程使用真实HolidayRuntime+真实C nano+真实三槽，只有设备边界为checksum输出和阻塞输入。实际顺序PCM×2→drain→capture→PCM×2→drain；正确关闭并释放worker，不打开真实音频。证据位于transition-20261115/en-holiday-002/isolated-notices-first。

001四组独立探针按原字节复制到新批次，62/36/18/20检查通过；owner故障探针只为新提示API补齐假Pipeline.start/cancel_token及假Output.drain_and_pause，原3个断言不变，3/3通过。现役核心16组回归通过。初次尝试直接给旧冻结探针指定新目录被旧输出边界正确拒绝，首失败已保留，非算法检查命中；未修改旧探针/期望。

## 原基线与现场日志

001的143项输入在修改前逐项核验并完整复制到transition-20261115/en-holiday-002/baseline-143。旧DELIVERY_FREEZE、FROZEN_MANIFEST、机械单和Harness原输出不改；当前源与旧冻结产生预期差异，另建本批清单，不掩盖变化或重跑旧单。

已独立核对Harness的DONE及13文件输出SHA，15文件共8169812B，五组139/139。只确认机械回执有效；pipeline组用调度故障夹具，dialogue无ASR，不宣称儿童/实板通过。

用户本次粘贴日志1149事件、13次真实ASR/决策；长篇generation8在17:29:44完成272段，cancelled=false，无failure。说明现场长篇播放确实发生；没有逐句参考转写、完整听审签字和测量停止延迟，仍不能推算成功率、完成真人20轮或代替一小时/S3验收。用户日志只在本地引用SHA和提炼，不上传、不保存raw录音。

下一步由用户重启并试听开关提示。本次修改未打开GUI/麦克风/声卡。新提示听感、快速切换实际听审、真人20轮、一小时、S3/实卡/电源充电继续pending。
