# 意图覆盖矩阵（INTENT_MATRIX）

说明：
- 本矩阵按"孩子可能怎么说 → 需要哪些实体 → 允许玩偶做什么 → 绝不能做什么 → 主机/板端实现证据"组织。
- **触发（示例 / 代码条件）**：给出一个代表性说法，并注明实际匹配条件；标"精确"表示代码用整句/白名单比对，换一种说法不保证命中。示例用于验收提问，不代表任意改述都能通过；未见改述另见 PARAPHRASES.md。
- **必需实体**：该意图要成立，识别文本中至少应存在的词/语义。
- **允许动作**：可接受的回答或动作；**禁止动作**：一票否决项。
- 判定：**覆盖**=静态代码可证有对应路径；**部分**=有路径但轮次/内容/触发面不足；**缺失**=无实现；**风险**=有实现但可能误触发、不可达或方向错误；**未能证实**=证据不足。所有判定均为静态，未做板端实机或儿童真声。
- 主机证据 = Second_Generation/english/；板端证据 = zcode-command-20261206/m31-full/harness/candidate-ui-fix/main/。

| 编号 | 意图 | 触发（示例 / 代码条件） | 必需实体 | 允许动作 | 禁止动作 | 主机证据 | 板端证据 | 判定 |
|---|---|---|---|---|---|---|---|---|
| I01 | 进入对话/问候 | Hi, I came back from school.（greeting 前缀） | 问候词 | 回问候并进入倾听 | 不回应/抢话 | holiday_dialogue.py:113-142；runtime 固定 hello | m31_router.c:28-39 FIXED_HELLO；app_main.c:213-243 | 覆盖 |
| I02 | 问身份/能力 | What can you do?（capability 问句） | you/can/do | 简述故事/音乐/节日话题 | 背长清单 | holiday_dialogue.py:510-511 | FIXED_CAPS（m31_router.c:28-39） | 覆盖 |
| I03 | 感谢 | Thanks for waiting for me.（thank 子串） | thank | 简短回应，不展开 | 长篇说教 | holiday_dialogue.py:791-794 | m31_router.c:1084-1091 FIXED_WELCOME | 覆盖 |
| I04 | 情绪：害怕 | I am scared of the thunder.（scared 类词） | scared/afraid 等情绪词 | 先接住，再问要不要说说/深呼吸 | 否定感受、说教 | 仅精确社交/QA（113-142,560-564） | m31_companion.c:44-52（scared 类）+56 二选一 | 部分 |
| I05 | 情绪：难过 | I feel sad about recess.（sad 类词） | sad/left out 等情绪词 | 接住并给一个轻追问 | 立刻换话题 | 同上 | m31_companion.c:44-52（sad 类）；m31_content.c:352-398 最多 2 轮 | 部分 |
| I06 | 只想聊聊 | I don't want a story, I just want to talk.（i don t want + story/song） | talk/just talk | 进入聊天，问"在想什么" | 只回 Okay | 未见专用入口（**未能证实**） | m31_companion.c:36-39 有词，但被 m31_router.c:1053 先拦截 → **不可达** | 风险 |
| I07 | 社交分享（非问题） | My little brother hid my rocket under the sofa.（第一人称分享） | I/my + 分享内容 | 承接并追问一句 | 回"没听懂" | holiday_dialogue.py:791-794（personal_share） | 无承接，落 FIXED_AGAIN（m31_router.c:1403-1411） | 部分 |
| I08 | 节日事实 | Is Christmas always on the same day?（Christmas + 问句） | Christmas + 日期/问句 | 给日期+一句解释 | 编造 | holiday_dialogue.py:689-704 | holiday_expansion 20 QA（静态存在，未实测） | 部分 |
| I09 | 节日改述/为什么 | Why do some people give presents at Christmas?（why + present + Christmas） | why/present + Christmas | 自然改述，不背课文 | 逐字念稿 | holiday_dialogue.py:583-590（groups×4 轮） | **不加载 dialogue.json（m31_holiday.c:78-81）** | 缺失 |
| I10 | 节日情绪 | I miss my dad at Christmas.（miss + 家人 + Christmas） | miss/家人 + Christmas | 接住+陪伴式追问 | 说"别难过" | holiday_dialogue.py:705-706 扩展场景 | m31_holiday.c:286-326 硬编码 CH-S01 场景 | 部分 |
| I11 | 游戏开始 | Can we play something silly?（play/start + game/riddle） | play/game/riddle | 进入游戏并说规则 | 直接讲答案 | holiday_expansion.py:227-309 | m31_router.c:1156-1178 + m31_holiday.c:366-395 | 覆盖 |
| I12 | 游戏答对/答错 | Is it a pumpkin?（当前游戏中的答案） | 答案/猜测 + 当前游戏 | 答对推进；答错给提示 | 答错就结束 | holiday_expansion.py:275-278 | m31_holiday.c:397-488 | 部分 |
| I13 | 谜语连续答错 | I don't know, give me a hint.（hint/don't know） | hint/don't know + 当前谜语 | 提示逐次具体，N 次后公布/结束 | 无限复读同一句 | 提示由 JSON 固定 | m31_holiday.c:397-488 固定 "Let's try that clue again." | 风险 |
| I14 | 科普：彩虹 | How does a rainbow show up after rain?（rainbow） | rainbow/rain | 6–9 岁能懂的解释 | 术语堆砌 | 仅 qa space 4 条 | m31_knowledge.c:11-38（rainbow） | 部分 |
| I15 | 科普追问 | But where do the colors come from?（colors/why + 上一主题） | colors/why + 上一主题 | 同主题再答 1–2 轮 | 换主题/复读首答 | 无独立科普模块 | m31_knowledge.c:61-67 仅一次 more；m31_content.c:221-238 最多 6 轮 | 部分 |
| I16 | 科普：不知道 | Do fish sleep with their eyes open?（未知主题） | fish/sleep（未知主题） | 如实说不知道+给可聊主题 | 编造 | holiday_dialogue.py:818-821 fallback | FIXED_KNOWLEDGE（m31_router.c:28-39） | 覆盖 |
| I17 | 故事：通用 | Tell me a story.（generic_story 精确白名单） | story | 随机/轮换一篇，读标题 | 每次同一篇 | holiday_dialogue.py:759-790 随机 | m31_router.c:584-592 **恒 S001** | 风险 |
| I18 | 故事：编号 | Story number forty-two, please.（story + number） | story + number | 识别明确即播 | 反复确认/默认第 1 | holiday_dialogue.py:623-642 直接播 | m31_router.c:1311-1318 先读标题确认 | 部分 |
| I19 | 故事：近似标题 | The one about the fir tree.（title 词） | 标题词（fir/tree） | 读实际候选并确认 | 默认第 1 | holiday_dialogue.py:759-790 choose_two | m31_router.c:1246-1345 offer_ranked_media | 覆盖 |
| I20 | 故事：作者唯一 | Something by Hans Christian Andersen.（作者名） | 作者名 | 直接播该作者唯一作品 | 追问多余问题 | 未见作者路由（**未能证实**） | m31_router.c:898-902 media.author_only | 部分 |
| I21 | 故事：作者多项 | Another one by Hans Christian Andersen.（作者名 + another） | 作者名 + another | 问 random 或读标题 | 默认第 1 | 未见（**未能证实**） | m31_router.c:903-907 只问 number/random；答标题可被 735-751 接住 | 部分 |
| I22 | 音乐：通用 | Play some music.（generic_music 精确白名单） | music/song | 播一首并说明 | 播故事 | holiday_dialogue.py:746-754 | m31_router.c:594-620 is_generic_music_request/next_music/offer_music | 覆盖 |
| I23 | 音乐：歌手 | Do you have a song by Bing Crosby?（歌手名 + song） | 歌手名 + song | 命中则播/确认 | 编造歌手 | 未能证实 | m31_router.c:848-909（music 类） | 未能证实 |
| I24 | 语音 Stop | Stop the story.（精确控制表） | stop + 媒体名词 | 暂停、存位置、回倾听 | 切歌/退出对话 | holiday_runtime.py:145-159；holiday_dialogue.py:518-522 | m31_router.c:1137-1154 + app_main.c:1879 | 覆盖 |
| I25 | 语音 Continue | Keep going.（精确控制表） | continue/resume/keep going | 从断点续 | 从头开始 | holiday_runtime.py:170-173；_resume_playback 211-245 | app_main.c:1859-1878 resume_bookmark | 覆盖 |
| I26 | 语音 Bye | Goodbye.（精确控制表） | bye/goodbye | 告别并停所有通道 | 继续播放 | holiday_runtime.py:184-197 | m31_router.c:1092-1102 | 覆盖 |
| I27 | 灯效切换 | Show me a different color.（light 词 + color/效果） | light + color/效果 | 换一种可区分灯效，不打断媒体 | 停音乐/退出 | 未见灯控实现（**未能证实**） | m31_light.c:351-371（14 种） | 部分 |
| I28 | 关灯/开灯 | Please turn the light off.（light + off/on） | light + off/on | 关灯；再说开灯回上一效果 | 关掉对话 | 未能证实 | m31_light.c:347,372-382 | 部分 |
| I29 | 否定 | I don't like green. / Don't stop.（don't + 动作/颜色） | don't + 动作/颜色 | 不变绿 / 不停 | 执行被否定动作 | holiday_dialogue.py:558-559 | m31_router.c:1053-1060 只回 "Okay." | 覆盖（语感不足） |
| I30 | 引述 | Mama said turn on the red light.（said + 灯控整句） | said + 灯控整句 | 识别为引述，问"你想做什么" | 直接开红灯 | holiday_dialogue.py:529-538（标题引述） | m31_router.c:951-964 | 覆盖（部分引述词） |
| I31 | 背景中文 | 该睡觉了（远处大人）（非 ASCII） | 非 ASCII/中文 | 不编造答案，保持倾听/提示说英文 | 用中文回答/乱答 | 未能证实（Router 未读） | m31_router.c:912-922 background.language | 覆盖（仅不答） |
| I32 | 复合请求 | Stop and turn on the blue light.（两个动作） | stop + light 两个动作 | 拆分或问先做哪个 | 只做一半且不说明 | holiday_dialogue.py:803 clarify | 无复合拆分；完整句实际落 fallback（m31_router.c:1338-1341），ASR 截成单指令时才只做一半 | 风险 |
| I33 | 听不清/沉默 | （含糊）Mumble mumble.（无有效词/低置信） | 无有效词/低置信 | 礼貌重问，不循环催 | 连续追问 | fallback.unclear + runtime 重试 | FIXED_AGAIN + app_main.c:574-583 8 秒去重 | 覆盖 |
| I34 | 提问 vs 命令 | Why did the music stop?（why + music + stop） | why + music + stop | 解释/承接，不执行 stop | 误当命令暂停 | holiday_dialogue.py:818-821 | m31_router.c:1246-1341 走 media 分支后落 fallback，不误暂停；但没有解释 | 风险 |

## 覆盖统计

- 覆盖：14 项（I01–I03、I11、I16、I19、I22、I24–I26、I29–I31、I33）
- 部分：13 项（I04、I05、I07、I08、I10、I12、I14、I15、I18、I20、I21、I27、I28）
- 风险：5 项（I06、I13、I17、I32、I34）
- 缺失：1 项（I09）
- 未能证实：1 项（I23）
- 合计：34 项；上表每行只取一个首值，无重复计数。

## 关键结论

1. **板端的强项集中在"媒体+按键+灯"**（I17–I28 的板端路径最完整），但 I22 只认 generic 白名单整句，换说法会掉到 media 名称查找；弱项集中在"对话深度"（I04–I09）。
2. **主机的强项是"确认/歧义/否定"**（I18、I19、I29、I30），但**情绪与科普没有专用模块**，靠 QA 库与社交精确句。
3. **两端都没有达标的**：3–6 轮情绪陪伴（I04/I05/I06）、节日自然改述（I09）、游戏/谜语收敛（I12/I13）。
4. **最危险的不是"不会答"，而是"答错方向"**：I06（入口不可达）、I17（每次同一篇）、I32（复合无拆分，落 fallback）、I34（问句落 media fallback，没有解释）。I32/I34 的"误动作"只在 ASR 截短时成立，必须用截短反例实测。