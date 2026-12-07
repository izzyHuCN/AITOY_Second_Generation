# 二代英文玩偶 · 对话与内容体系 缺口报告（GAP_REPORT）

- 审计对象：二代端侧英文玩偶（6–9 岁，美式英语，圣诞/万圣陪伴）的对话、内容、按键与语音控制体系。
- 审计方式：**只读静态审计** + 主机侧代码/内容抽样。未占用串口、未烧录、未写 TF、未新采集儿童音频、未上传/下载、未训练、未改动 014 内容包/固件/生产源码。
- 结论口径分四级：**主机**（PC 参考实现，可运行但本次未取得运行输出）、**板端**（现役候选 C 源码，静态审查）、**真人儿童**（无数据）、**未能证实**（证据不足，不作推断）。
- 证据定位：`主机` = Second_Generation/english/；`板端` = zcode-command-20261206/m31-full/harness/candidate-ui-fix/main/（与 zcode-legacy-board/m31-full/harness/candidate-legacy-8000/main/ 逐文件同哈希）；`内容` = production_library/user-test-014/。
- 输入哈希与文件清单见同目录 `HASHES.json`。

## 1. 结论摘要

**一句话判断：主机侧有一套"可解释、带确认与否定守卫"的对话参考实现，板端侧有一套"按键/媒体/灯控扎实、但对话深度与内容接入明显不足"的工程实现；两者不是同一套行为，且没有任何板端实机或真人儿童证据。按规格 3.5/3.6 的"3–6 轮"标准，主机与板端均未达标。**

| 维度 | 主机 | 板端 | 判定 |
|---|---|---|---|
| 上下文轮次 | 硬上限 4 轮/120 秒（`holiday_dialogue.py:470-471`） | 单值 pending，30 秒过期（`m31_router.c:12,15`） | **均低于 3–6 轮上沿** |
| 情绪陪伴 | 无专用状态机，仅精确社交句 + QA 库 | 有状态机但 1–2 轮（`m31_companion.c`、`m31_content.c:379`） | **部分，未达 3–6 轮** |
| 节日常识/改述 | 加载 `dialogue.json`（12/11 组×4 轮） | **完全不加载**（`m31_holiday.c:78-81`） | **板端缺失** |
| 通用问答 | 加载 `common/qa`（60 条/183 问句） | **不加载**（grep 0 命中） | **板端缺失** |
| 科普 | 无独立模块（仅 qa 中 space/animals 各 4） | 13 主题×1 追问 + 8 主题×0–3 追问 | **轮次不足** |
| 游戏/谜语 | JSON 脚本 3–6 行，固定推进 | 脚本 sequence，错误固定回同一提示 | **无自适应上限** |
| 媒体点播 | 编号直播、标题候选、作者随机/读标题 | 编号先确认、generic 恒 S001、作者多项只问 number/random | **两端不一致** |
| 语音控制反例 | 否定/引述/愿望有守卫（`holiday_dialogue.py:558-559,529-538`） | 否定前缀、非 ASCII、引述有守卫（`m31_router.c:912-922,951-964,1053-1060`） | **文本层基本覆盖；歌词/旁白无场景判别** |
| 按键状态表 | 由 runtime 实现（`holiday_runtime.py`） | 与规格 4.1 逐条对应（`app_main.c:2046-2144`） | **板端静态通过** |
| 2/5 分钟 | `g_remind_us/g_off_us`（`app_main.c:2516-2521`） | 同左 + 深睡双键唤醒（`app_main.c:2329-2353`） | **静态通过，未实测** |
| 真人儿童 | 无 | 无 | **未能证实** |

缺口计数：**P0 3 项、P1 15 项、P2 11 项（合计 29 项）**；另有 4 项静态已实现、8 项"未能证实/未实测"。

## 2. 缺口清单

### 2.1 上下文与多轮（A）

| ID | 级别 | 缺口 | 证据 | 影响 |
|---|---|---|---|---|
| GAP-A1 | P0 | 主机主路径硬上限 4 轮，且 120 秒无输入即 clear()，达不到规格 3.5 的 3–6 轮上沿 | `holiday_dialogue.py:465-471`：if self.last_time ... >120 or (self.turns>=4 and not expanded ...): self.clear() | 第 5 轮起丢失主题/节日/待确认选择；长对话被截断 |
| GAP-A2 | P1 | 板端情绪陪伴只有单 stage、最多 2 轮，低于 3–6 轮 | `m31_companion.c:5`（WAIT_NONE/CHOICE/DETAIL/CLOSE 单实例）、`m31_companion.c:64-80`；`m31_content.c:379`（social_turns>=2 即结束） | 孩子讲第二件心事就收尾，无法形成陪伴感 |
| GAP-A3 | P1 | 板端会话上下文是"单个 pending + 30 秒"，换话题即丢 | `m31_router.c:12`（PENDING_MS 30000）、`m31_router.c:15`（PEND_MEDIA/RIDDLE/QA/ACOUSTIC_MEDIA/MEDIA_CHOICE/AUTHOR 单枚举） | 30 秒后回答"yes"不再指向原问题；不可能有 3–6 轮主题记忆 |
| GAP-A4 | P2 | 主机 120 秒清空与规格"安静等待、不催"冲突；2 分钟提醒在 runtime 层，但对话状态在 2 分钟时已被清 | `holiday_dialogue.py:470` 与 `holiday_runtime.py:315-396` | 提醒响起时对话主题已丢失，孩子回答"yes"会落空 |
| GAP-A5 | P1 | 主机无情绪专用状态机：情绪句只走 _SOCIAL_REPLIES 精确匹配或 QA 库 | `holiday_dialogue.py:113-142`（约 29 条精确句）、`holiday_dialogue.py:560-564` | "先接住再追问"只能靠固定句，未见 3 轮情绪引导 |
| GAP-A6 | P2 | 板端节日活动时不接情绪：router 先判 holiday 活跃（`m31_router.c:1362-1378`），companion 仅在非 holiday 活动时进入（`m31_router.c:1122-1129`） | 同上 | 圣诞/万圣对话中孩子说"我今天很难过"可能被当成节日话题处理或落空 |
| GAP-A7 | P1 | 板端 companion 开场白被 router 否定守卫拦截："I don't want a story, I just want to talk" 在 `m31_router.c:1053-1060` 以 i don't 开头直接回 "Okay."，永远到不了 `m31_companion.c:36-39` | `m31_router.c:1053-1060` 早于 `m31_router.c:1122-1129` | 该条"只想聊聊"入口实际不可达，静态可证 |

### 2.2 内容与知识（B）

| ID | 级别 | 缺口 | 证据 | 影响 |
|---|---|---|---|---|
| GAP-B1 | P0 | 板端完全不加载 christmas/dialogue.json、halloween/dialogue.json（12/11 组×4 轮），节日常识与自然改述在板端不存在 | `m31_holiday.c:78-81` 只加载 common/holiday_expansion/{christmas,halloween}.json；全目录 grep dialogue.json 0 命中 | 规格 3.6 第 96 行"圣诞万圣都要有自然改述"在板端无内容来源 |
| GAP-B2 | P0 | 板端不加载 common/qa（60 条答案/183 问句），014 的问答库未接入固件 | 板端 *.c grep index.json、common/qa、questions.json 均 0 命中；知识仅硬编码 `m31_knowledge.c:11-38` 与 `m31_content.c:8-36` | 孩子问日常/身份/情绪类通用问题，板端只能落到 13+8 个主题或 FIXED_KNOWLEDGE |
| GAP-B3 | P1 | 任务书所称"科普 16 条 + 46 追问"在 014 中不存在 | 014 无 science 数据集；实际 `m31_content.c:8-36` 8 主题/18 追问，`m31_knowledge.c:11-38` 13 主题×1 追问；common/qa 中 space 4 + animals 4 | 文档与内容不符，验收无对应基线 |
| GAP-B4 | P1 | 科普轮次不足：knowledge 只允许追加一次 more | `m31_knowledge.c:61-67`（给出 more 后 active=NULL） | 同一主题最多 2 轮，低于规格 3.6 第 85 行"2–3 轮" |
| GAP-B5 | P1 | 游戏/谜语无"第几次提示→公布答案/结束"上限，错误固定回同一句，可能无限循环 | `m31_holiday.c:397-488`：错误或被否定回 "Let's try that clue again.|<last_toy>" | 孩子连续答错时体验停滞；与规格 3.6 第 91 行"给提示、不直接公布答案"只完成一半（无收敛） |
| GAP-B6 | P2 | 板端场景的"接住情绪"是固定首句+固定收尾，8 个脚本场景，非生成式陪伴 | `m31_holiday.c:490-531`（exit 固定 "Okay. We can stop here. Your grown-up is nearby..."）、`m31_holiday.c:286-326`（含 CH-S01/CH-S06 等硬编码） | 孩子重复同一情绪时只会复读脚本 |
| GAP-B7 | P2 | 主机社交 29 条精确句与板端 social_entries 是两套内容，行为不一致 | `holiday_dialogue.py:113-142` vs `m31_content.c:37-65` | 主机验收通过不代表板端同样回应 |
| GAP-B8 | P1 | generic_story 白名单含 4 条 ASR 变体整句（player story / lay story / tell me of pruismas stoy / tell me a crestm my story），有"特判原句"风险 | `m31_router.c:1264-1269` | 若这些来自测试样本，违反规格 3.6 第 98 行"禁止把刚测句子加进固定库"；需确认为何加入 |

### 2.3 媒体点播（C）

| ID | 级别 | 缺口 | 证据 | 影响 |
|---|---|---|---|---|
| GAP-C1 | P1 | 板端 generic 故事恒为 S001 The Fir Tree，无随机、无轮换 | `m31_router.c:584-592` 的 `offer_first_story()`，内部 `m31_media_find(M31_KIND_STORY, 1, &entry)` 恒取编号 1；主机 `holiday_dialogue.py:759-790` 随机 | 孩子每次说"讲个故事"都同一篇，明显机械 |
| GAP-C2 | P2 | 板端明确编号也先读标题确认，与规格 3.7 第 102 行"识别明确就播放"有差异；主机直接播 | `m31_router.c:1311-1318`（注释自述 exact-number 以前静默播放）；`holiday_dialogue.py:623-642` | 多一次确认，低龄儿童可能以为没听懂 |
| GAP-C3 | P2 | 板端作者多项只问 "Which one? Say a number, or random."，不读候选标题 | `m31_router.c:903-907` | 规格 3.7 第 109 行允许"问 random 或读标题"；只问 random 勉强合规，但不会读标题即信息不足 |
| GAP-C4 | 已实现 | 作者唯一直接播、作者 random、标题+作者精确匹配均实现 | `m31_router.c:862-889,898-902`（media.title_author / media.author_only） | 这是板端媒体点播的强项 |
| GAP-C5 | P2 | 语音点播自然结束只 "I am listening."，规格示例是 "That was nice. What next?" | `app_main.c:1214-1226` | 缺内容反馈；"只提醒一次"本身满足 |
| GAP-C6 | P1 | 故事作者数据存在，但固件内嵌索引是否为当前 014 版本未能证实 | common/catalog.json 1500/1500 有 author；media_index_report.json 2026-11-30；`app_main.c:2446-2448` 用编译期数组 | 若内嵌索引早于 014 更新，作者/别名可能缺失（**未能证实**） |
| GAP-C7 | P2 | 歌手点播静态路径存在，但未实测 | `m31_router.c:853-857`（music/song → music 类）+ `m31_router.c:848-909` | 需板端验证 "song by Bing Crosby" 类请求 |

### 2.4 控制与反例（D）

| ID | 级别 | 缺口 | 证据 | 影响 |
|---|---|---|---|---|
| GAP-D1 | P1 | 否定前缀统一只回 "Okay."，无自然承接；"Don't stop" 虽不停，但不续播/不解释 | `m31_router.c:1053-1060` | 满足"不误触发"，不满足陪伴语感；规格 3.5 要求承接 |
| GAP-D2 | P1 | 引述判定只覆盖 said/says/the word/what does + 控制词，缺 told/asked；完整句 "Mom told me to stop" 因控制表要求整句（`m31_router.c:276-292`）不会误停，会落 fallback；ASR 截短成 "stop" 时仍有误触发风险 | `m31_router.c:951-964`、`:276-292` | 与规格 3.8 第 133 行"引述不得误触发"有缺口，需补 told/asked 或改为场景判定，并用截短 ASR 反例实测 |
| GAP-D3 | P2 | 非 ASCII 一律 background.language，不区分"背景中文"与"孩子在说中文" | `m31_router.c:912-922` | 符合"不编造答案"，但不会引导回英文，也无中文支持声明 |
| GAP-D4 | P2 | 灯控白名单 ≤10 词，"make it red" 类需命中；否定由 1053 先挡 | `m31_router.c:311-331`、`m31_router.c:1053-1060` | "I don't like green" 不变绿（合规）；但 "Can you turn the green light off?" 需实测 |
| GAP-D5 | P1 | 歌词/旁白误停无法从文本层根治：play_control 只匹配整句命令，歌词里的单句 "stop" 仍会暂停；无"正在播放媒体"的场景上下文判别 | `m31_router.c:276-292`（精确表）、`m31_router.c:1137-1154`（PAUSE 分支） | 规格 3.8 第 133 行"歌词/旁白不得误停"在静态层不可证，需 ASR/时序策略或实测 |
| GAP-D6 | P1 | 板端闲聊无承接落点：非疑问、非媒体、非节日的句子最终 FIXED_AGAIN（fallback.unclear） | `m31_router.c:1403-1411` | 孩子说 "My hamster is named Bob." 只得到 "I did not catch that..."，与规格 3.5"换话题能承接"冲突 |

### 2.5 按键、提醒与稳定性（E）

| ID | 级别 | 缺口 | 证据 | 影响 |
|---|---|---|---|---|
| GAP-E1 | 已实现 | 非对话按键状态表与规格 4.1 逐条对应：同键下一项、异键第一次只暂停、U10 长按只停 BGM | `app_main.c:2046-2144`、`app_main.c:104-110` | 板端静态通过；仍需实机确认 600ms 阈值手感 |
| GAP-E2 | P1 | 长按 600ms、松手才触发，属"按住说话"型；规格未定阈值（第 11 节待拍板） | `app_main.c:2003`（now-t1>=600 ? EV_KEY1_LONG） | 低龄儿童可能按不到 600ms；且松手才触发与"按住"直觉不同 |
| GAP-E3 | P2 | 2 分钟提醒每 2 分钟重复，直到 5 分钟休眠（最多 2 次）；接近"催促"边界 | `app_main.c:551-569`（g_remind_us 到期即再提醒）、`app_main.c:2516-2521` | 规格 3.10 第 160 行"不得变催促循环"，2 次是否可接受需产品拍板 |
| GAP-E4 | 已实现 | 语音 Stop 只暂停不切歌、Continue 需已暂停、Bye 停所有通道 | `holiday_runtime.py:145-173,184-197`；板端 `m31_router.c:1092-1102,1137-1154`、`app_main.c:1859-1878` | 静态通过 |
| GAP-E5 | 已实现 | 无断点 U9 短按保持监听；有断点则恢复 | `app_main.c:2091-2097`、`app_main.c:1228-1239` | 静态通过 |

## 3. "未能证实"与"未实测"清单

| 项 | 状态 | 原因 |
|---|---|---|
| 板端实机对话/按键/媒体 | **未实测** | 本次只读审计，未占串口、未烧录；所有"板端通过"仅指源码静态可证 |
| 真人儿童听感与可用性 | **未能证实** | 无儿童录音/观察；014 dialogue.json 自身 human_child_listening: "pending" |
| 1 米收音、背景噪声、ASR 误识率 | **未能证实** | 无音频采集与板端日志 |
| 固件内嵌 media_index 与 014 一致 | **未能证实** | 报告生成于 2026-11-30，未见本次重新生成/比对记录 |
| 歌词/旁白不误停 | **未能证实（静态风险）** | 文本层无播放上下文判别；需板端播放中实测 |
| 作者点播的歌手/故事双类别歧义 | **未能证实** | 静态路径存在，未运行 |
| 主机运行行为 | **未取得运行输出** | 探针脚本运行 120 秒超时（card validation 重），未获结果；不据此断言 |
| 长故事 10 分钟、30–60 分钟稳定、电池 | **未能证实** | 未上电测试 |

## 4. 根因判断（不改代码，仅指出结构性问题）

1. **两套实现分叉**：主机 HolidayDialogue（english/）与板端 m31_router.c 各自演进，内容加载范围、确认策略、generic 行为均不同。验收若只跑主机，会系统性高估板端。
2. **板端"对话"本质是路由表 + 脚本**：没有通用上下文记忆，靠 pending 单值与 30 秒窗口；m31_companion.c / m31_content.c 是补丁式状态机，不是统一对话状态机。规格 3.5 的 3–6 轮情绪陪伴在结构上缺一层"会话状态"。
3. **内容接入不完整**：014 的 dialogue.json 与 common/qa 在板端未被加载，等于把最像"对话"的两块内容留在了 PC；板端只有 holiday_expansion 与硬编码知识。这是板端对话深度的主因。
4. **否定/引述守卫是"前缀规则"**：能挡住规格点名的句子，但不理解语义；m31_router.c:1053 一刀切 "Okay." 还顺手把 companion 入口挡死（GAP-A7）。
5. **无收敛机制**：游戏/谜语/科普追问都没有"最多几轮/几次提示"的显式计数（knowledge 只有一次 more），规格要求的"有提示与结束"只实现了一半。

## 5. 建议的修复顺序（供负责会话决策，不是本审计的改动）

1. **P0-1**：板端接入 dialogue.json（至少 12+11 组×4 轮）与 common/qa 的按需子集；先做"能加载、能命中、能续 3 轮"，不做生成式。
2. **P0-2**：给板端加一层最小会话状态（topic + turns + last_entity + pending，TTL ≥120 秒），替代单值 30 秒 pending；情绪/科普/节日共用。
3. **P0-3**：把 A7 的 companion 入口从否定守卫里救出来（先判"只想聊聊"意图，再走否定）。
4. **P1**：游戏/谜语/科普加显式轮次与提示上限；generic 故事改为随机/轮换；引述判定补 told/asked；补闲聊承接 fallback。
5. **P2**：编号直播策略、结束语内容反馈、2 分钟提醒次数、600ms 阈值，交产品拍板后统一。

## 6. 与任务书交付物对应

- 意图覆盖矩阵 → INTENT_MATRIX.md
- 6 组 3–6 轮脚本 → DIALOGUE_SCRIPTS.md
- 20 条未见改述 → PARAPHRASES.md
- 反例（歌词/旁白/否定/背景中文/引述灯控）→ NEGATIVE_CASES.md
- 15 项验收对照 → ACCEPTANCE.md
- 输入/交付哈希 → HASHES.json
