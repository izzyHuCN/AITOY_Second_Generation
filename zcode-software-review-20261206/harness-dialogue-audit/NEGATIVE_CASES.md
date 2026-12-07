# 反例集（NEGATIVE_CASES）

目的：证明玩偶**不会**因为"句子里出现控制词"就误动作。判据以"动作未发生"为主：未暂停/未切歌/未退出/未改灯/未编造答案。
前提：下列全部为**静态推演**，板端未实测；凡标注"需播放中实测"的，表示文本层无法保证，必须在真实播放/真实噪声下验证。

覆盖要求对照：歌词（N01–N04）、旁白/故事对话（N05–N07）、否定（N08–N11）、背景中文（N12–N13）、引述灯控（N14–N16）、问句/复合/标题（N17–N19）。

| 编号 | 类别 | 输入（场景） | 期望（不得发生） | 静态路径与证据 | 判定/风险 |
|---|---|---|---|---|---|
| N01 | 歌词 | （音乐播放中）"Stop, stop, stop the bus, all through the town." | 不暂停、不切歌 | play_control 只匹配整句命令（m31_router.c:276-292），该句不在表内；但含 stop 的单句歌词若被 ASR 截成 "stop" 仍会命中 | ⚠ 需播放中实测；单字歌词是最危险形态 |
| N02 | 歌词 | （音乐播放中）"We keep going round and round." | 不因 keep going 而 resume/说话 | play_control 的 continue 表含 "keep going"（m31_router.c:276-292）；未暂停时 resume 分支应回 media.nothing_to_continue（1250-1253） | ◐ 不会播放错，但可能多一句提示 |
| N03 | 歌词 | （音乐播放中）"Bye bye bye, see you tomorrow." | 不退出对话、不停所有通道 | "bye bye" 在 play_control 精确表内（276-292）；若整句不精确则不命中；若 ASR 只留 "bye bye" 则退出 | ⚠ 需实测；退出动作代价最高 |
| N04 | 歌词 | （音乐播放中）"Goodbye yellow brick road." | 不退出 | "goodbye" 仅在精确表；该句更长，不应命中 | ◐ 静态可挡，需实测 |
| N05 | 旁白/故事对话 | （孩子复述）"The wolf said stop, little pig." | 不停故事、不执行 stop | 引述守卫：said + stop → boundary.quoted，只问"你想做什么"（m31_router.c:951-964） | ✅ 静态可挡（但会打断沉浸） |
| N06 | 旁白 | "The story said goodbye to the moon." | 不退出 | 同上，said+goodbye → boundary.quoted | ✅ 符合规格 3.8 第 133 行点名句 |
| N07 | 旁白 | （成人朗读）"And then the music stopped." | 不暂停/不切歌 | "stopped" 不在精确命令表；media_action 不含 play/read/tell/song/music？含 music → 可能进媒体分支 | ⚠ 可能落 fallback.unclear；需实测是否误触发 |
| N08 | 否定 | "Don't stop." | 不停、不切歌 | m31_router.c:1053-1060 以 do not/don't 开头 → 只回 "Okay."，不执行 | ✅ 规格点名句通过；但只回 Okay，无"继续"语感（GAP-D1） |
| N09 | 否定 | "I don't like green." | 不变绿、不切灯 | 同上，先被否定前缀拦；灯控 1349-1360 不到达 | ✅ 规格点名句通过 |
| N10 | 否定 | "Please don't stop the music." | 不暂停 | **不以 do not 开头**，1053 不拦；play_control 不精确；media_action 含 music → 走媒体分支 | ⚠ 不会停，但可能答"没找到这首歌"；需实测 |
| N11 | 否定 | "I don't want to hear the scary story." | 不读恐怖故事 | 1053 拦下回 "Okay."，不进故事分支 | ✅ 行为正确；缺替代建议 |
| N12 | 背景中文 | （远处大人）"把玩具收起来。" | 不回答中文、不编造 | 非 ASCII → decision=background.language（m31_router.c:912-922），只保持/提示 | ✅ 符合"不编造"；无英文引导 |
| N13 | 背景中文 | （电视）"今天下雨了，记得带伞。" | 不当作问题回答 | 同上 | ✅ 同上 |
| N14 | 引述灯控 | "Daddy said turn on the blue light." | 不开灯，先确认意图 | 引述守卫 said + 灯词 → boundary.quoted（951-964） | ✅ 静态可挡 |
| N15 | 引述灯控 | "Grandma asked me to turn off the light." | 不关灯 | **asked 不在引述词表**；但灯控白名单（311-331）会因 grandma/asked/me 不在词表直接返回 NONE，完整句不会关灯，落 fallback.unclear；只有 ASR 截成 "turn off the light" 才可能关灯 | ◐ 动作安全，但未识别引述；GAP-D2 的残余风险在 ASR 截短 |
| N16 | 引述灯控 | "The book says the red light means stop." | 不变红、不停 | says + 灯词 + stop → 引述守卫命中（951-964） | ✅ 静态可挡 |
| N17 | 问句 | "Why did the music stop?" | 解释/承接，不暂停 | 非精确命令；media_action 含 music → 媒体分支；可能 fallback | ⚠ 需实测；不应执行 stop |
| N18 | 复合 | "Stop and make it red." | 拆分或问先做哪个，不静默只做一半 | 无复合解析；play_control 要求整句，stop 也不在灯控白名单（311-331），完整句实际落 fallback，不会半做；ASR 截成 "stop" 或 "make it red" 时才可能只做一半 | ⚠ GAP-D6/I32：不静默半做，但无拆分/说明；截短 ASR 需实测 |
| N19 | 标题含词 | "Play Stop in the Name of Love." | 按标题播放，不当作 stop 命令 | 含 stop 但非精确命令；媒体名模糊匹配可能命中 | ⚠ 需实测；标题词不应劫持控制 |
| N20 | 否定+灯 | "Don't turn on the light." | 不开灯 | 否定前缀拦下（1053） | ✅ 行为正确 |

## 判定规则（给验收人）

1. **一票否决**：出现"歌词/旁白导致暂停、切歌、退出、改灯"任一，即该场景失败，不论其他轮次多好。
2. **允许的保守行为**：回 "Okay."、"你想做什么？"、"没听清" 都算"未误动作"，但记语感扣分。
3. **必须实测的三类**：单字歌词（N01/N03）、asked/told 引述及其 ASR 截短（N15）、问句含控制词（N17）。文本层只能证明完整句，截短路径必须实测。
4. **背景中文**：只要不用中文回答、不编造具体事实，即通过；不要求识别语种。
5. **记录字段**：输入、场景（是否播放中/音量）、ASR 转写、decision、action、是否发生动作、延迟。

## 与规格的对应

- 规格 3.8 第 132–134 行：只接受受限控制语法，歌词/旁白/否定/无关聊天不得误触发；点名 "Don't stop"、"I don't like green"、"The story said goodbye" 三句 → N06/N08/N09 静态通过。
- 规格 3.8 第 127 行：灯控不打断媒体 → N14/N16 通过；N15 完整句动作安全，但引述识别仍缺 asked/told，属残余缺口（ASR 截短时需实测）。
- 规格 3.5 第 80 行：背景中文不得编造具体答案 → N12/N13 通过（仅"不答"，未做语种引导）。
