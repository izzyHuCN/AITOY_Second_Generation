# 六组对话脚本（DIALOGUE_SCRIPTS）

用途：作为**验收提问脚本**，不是"背答案"清单。儿童台词为本次拟写的自然说法（避免与现有内容库重复），允许 ASR 误识；判分看**意图是否被接住、是否多轮、是否守住禁止动作**，不要求玩偶逐字复述。
记录要求（规格 10 第 284 行）：每轮记录儿童原话、ASR 转写、路由 decision、动作、等待时长、错因。板端脚本目前**全部未实测**，下表"板端"列只能是静态预期。

标记：✅ 静态有路径；◐ 有路径但轮次/内容不足；✗ 无实现；⚠ 可能误触发；? 未能证实。

---

## 组 1｜情绪陪伴（6 轮，目标：先接住→给选择→不催→收尾）

| 轮 | 儿童原话 | 期望玩偶（意图级） | 期望状态/动作 | 主机 | 板端 | 风险 |
|---|---|---|---|---|---|---|
| 1 | The thunder woke me up and my tummy feels funny. | 接住"害怕"，给"说说/深呼吸"两个选择，不说教 | 进入情绪态，等待选择 | ◐ 仅社交/QA 精确句 | ✅ m31_companion.c:44-52（scared）+56 | 主机无情绪状态机 |
| 2 | I don't want to talk about it. | 允许退开："好，我们也可以安静一下" | 保持情绪态但不追问 | ◐ | ✅ m31_content.c C14（don't want to talk about it） | 与 router 否定守卫的先后需实测 |
| 3 | Can we just sit for a minute? | 同意安静陪伴，不填满沉默 | 静默等待，不催 | ? 无对应 | ⚠ 可能落 fallback.unclear | 板端无"安静陪伴"分支 |
| 4 | I think I heard it again. | 回到害怕，引导一次慢呼吸 | 给呼吸引导 | ◐ | ✅ m31_companion.c:64-73（breath） | 单 stage，可能已回 WAIT_NONE |
| 5 | Okay, I did one big breath. | 肯定努力，问要不要继续说 | 推进到"说"或收尾 | ◐ | ✅ m31_companion.c:74-76 | 只 2 轮上限（m31_content.c:379） |
| 6 | I feel better now, thank you. | 温暖收尾，不强行续聊 | 退出情绪态，回倾听 | ✅ 113-142 thanks/bye | ✅ m31_router.c:1084-1091 | — |

判分：3 轮内必须出现"接住+选择"，不得出现"别怕/没什么好怕的"；第 5 轮若玩偶已结束对话，记 ◐ 不记 ✅。
知识依据：规格 3.5 第 71–80 行；m31_companion.c:44-56；m31_content.c:37-65。

---

## 组 2｜游戏（6 轮，目标：逐轮推进、记得上一轮、答错给提示）

| 轮 | 儿童原话 | 期望玩偶（意图级） | 期望状态/动作 | 主机 | 板端 | 风险 |
|---|---|---|---|---|---|---|
| 1 | Can we play a silly game about animals? | 接受并说一条规则/第一个线索 | 进入 game | ✅ holiday_expansion.py:227-309 | ✅ m31_router.c:1156-1178；m31_holiday.c:366-395 | 板端按关键词选 game，可能选到非动物题 |
| 2 | I pick the elephant. | 记住选择，给下一步 | game 推进 | ✅ | ◐ 脚本 sequence 固定 | 板端不记录"孩子选了什么" |
| 3 | Because elephants have big ears? | 判断对错；错则给具体提示 | 提示 1 | ✅ | ◐ m31_holiday.c:397-488 | 错误固定回同一句 |
| 4 | Give me a hint. | 给更具体的提示，不直接公布 | 提示 2 | ✅ | ◐ | 无"第几次提示"计数 |
| 5 | Is it a bat? | 若接近答案则确认并收束 | 结束/下一题 | ✅ | ◐ | 板端可能继续要 yes/one more |
| 6 | That was fun, one more round. | 再来一轮或礼貌说明只能一轮 | 轮转/结束 | ✅ | ◐ m31_holiday.c:397-488 | 可能复读同一题 |

判分：4 轮内必须出现"具体提示"而非复读；第 6 轮必须能结束或换题，不得无限循环。
知识依据：规格 3.6 第 88、91 行；holiday_expansion.py:17-24、227-309；m31_holiday.c:397-488。

---

## 组 3｜解谜（5 轮，目标：猜错→提示→再猜→公布/结束）

| 轮 | 儿童原话 | 期望玩偶（意图级） | 期望状态/动作 | 主机 | 板端 | 风险 |
|---|---|---|---|---|---|---|
| 1 | Do you know a riddle about snow? | 选一条雪主题谜语并出题 | 进入 riddle | ✅ holiday_expansion.py:227-309 | ✅ m31_router.c:1156-1178；m31_holiday.c:366-395（按 winter 关键词） | — |
| 2 | I think it is a snowman. | 不直接公布；说"再想想"并给方向 | 提示 1 | ✅ | ◐ | — |
| 3 | A hint please. | 给第二个、更具体的提示 | 提示 2 | ✅ | ◐ m31_holiday.c:397-488 | 与轮 2 可能同一句 |
| 4 | Is it ice? | 判错并给最后提示 | 提示 3 | ✅ | ◐ | 无上限 |
| 5 | Tell me the answer. | 公布答案并自然收尾 | 结束 riddle | ✅ holiday_expansion.py:227-309（SKIP/结束） | ⚠ 板端无"公布答案"分支，可能继续提示 | 规格 3.6 第 91 行只实现"给提示"，未实现"收束" |

判分：5 轮内必须出现≥2 条不同提示 + 1 次收束；不得每轮同一句。
知识依据：规格 3.6 第 91 行；holiday_expansion.py:21（SKIP_RE）、227-309；m31_holiday.c:397-488。

---

## 组 4｜科普（5 轮，目标：适龄解释→同主题追问 2 轮→不知道要诚实→换主题能接）

| 轮 | 儿童原话 | 期望玩偶（意图级） | 期望状态/动作 | 主机 | 板端 | 风险 |
|---|---|---|---|---|---|---|
| 1 | Why is the sky blue? | 6–9 岁能懂的解释（光/空气），不堆术语 | 进入科普主题 C01 | ◐ common/qa space 4 条 | ✅ m31_content.c C01 | 板端 8 主题，命中即答 |
| 2 | But why does it look red at sunset? | 同主题第 2 轮解释 | C01.F1 | ◐ 仅节日 context_requests（669-688） | ✅ m31_content.c C01.F1 | 主机无同主题科普续讲 |
| 3 | Where does the red come from? | 同主题第 3 轮或诚实说"这个问题很深" | C01.F2 | ✗ | ✅ m31_content.c C01.F2（之后耗尽） | 第 3 轮后板端说"问完了"，易显机械 |
| 4 | Do you know why cats purr? | 不知道就如实说 + 给一个可聊主题 | fallback.knowledge | ✅ holiday_dialogue.py:818-821 | ✅ FIXED_KNOWLEDGE（m31_router.c:28-39） | — |
| 5 | Then tell me about the moon. | 换主题承接，不重复"不知道" | 新主题 C02/知识库 | ◐ | ✅ m31_knowledge.c:11-38（moon） | 板端 knowledge 与 content 两套，可能答法不一致 |

判分：第 2–3 轮必须同主题深入且不重复首答；第 4 轮不得编造；第 5 轮必须切换成功。
知识依据：规格 3.6 第 85、94 行；m31_content.c:8-36、221-238；m31_knowledge.c:11-38、61-73。

---

## 组 5｜节日（6 轮，目标：自然改述、事实+情感、不背课文）

| 轮 | 儿童原话 | 期望玩偶（意图级） | 期望状态/动作 | 主机 | 板端 | 风险 |
|---|---|---|---|---|---|---|
| 1 | I can't wait for Christmas. | 共鸣 + 一句开放式追问 | 进入 christmas 主题 | ✅ holiday_dialogue.py:583-590 附近；扩展 CH-S06 | ◐ m31_holiday.c:286-326 硬编码 CH-S06 | 板端只走 8 场景脚本 |
| 2 | Why do people put a tree in the house? | 自然改述（不是背"December 25..."） | meaning facet | ✅ 583-604（groups×4 轮） | ✗ 不加载 dialogue.json（78-81） | 板端无改述内容 |
| 3 | My grandma says baby Jesus was born then. | 接住"这是你家的说法"，再补"别人有别的习俗" | 多视角 | ✅ 689-704（inclusion） | ✗ | 板端可能只回固定句 |
| 4 | Do you think Santa is real? | 不撒谎也不否定，给"想象/传统"的说法 | 敏感边界 | ◐ 扩展 CH-S05 | ◐ CH-S05 脚本 | 两端都需人工确认措辞 |
| 5 | I want to give my mom something. | 给一个可执行的小建议，问她想做什么 | gifts facet | ✅ 669-688 context_requests | ◐ 扩展 QA（CH-Q 里 gifts） | 板端 QA 匹配靠整句/2 词 |
| 6 | I'm a little sad it's over. | 接住失落，肯定"等待也是节日的一部分" | 收尾情绪 | ◐ 无节日情绪专用 | ◐ m31_companion 仅在非 holiday 活动时进入（1122-1129） | 节日中的情绪可能不被接住（GAP-A6） |

判分：第 2 轮不得逐字念稿；第 3 轮必须体现"不同家庭不同"；第 6 轮必须接住情绪而非转话题。
知识依据：规格 3.6 第 96 行；dialogue.json（12 组×4 轮，human_child_listening=pending）；m31_holiday.c:78-81、286-326。

---

## 组 6｜媒体（5 轮，目标：编号/标题/作者、语音单项、断点续播）

| 轮 | 儿童原话 | 期望玩偶（意图级） | 期望状态/动作 | 主机 | 板端 | 风险 |
|---|---|---|---|---|---|---|
| 1 | Play story number one hundred and twenty. | 识别编号，读标题并确认/或直接播 | PEND_MEDIA(120) | ✅ 623-642 直接播 | ◐ 1311-1318 先确认 | 两端策略不同 |
| 2 | The Fir Tree. | 按标题命中（若指 S001）并播/确认 | 播放 | ✅ 523-538 | ✅ 1196-1214 / offer_ranked_media | — |
| 3 | Something by Hans Christian Andersen. | 作者唯一则播，多项则问 random/读标题 | PEND_AUTHOR | ? 未能证实 | ✅ 848-909 | 板端多项不读标题 |
| 4 | Stop for a moment. | 暂停、存位置、回倾听 | PAUSE+bookmark | ❌ 当前 command_from_text 只认精确集（bargein.py:21-24），本句不命中；需归一化后才会走 145-159 | ❌ m31_router.c:276-292 只认整句，本句不命中；1137-1154 不会触发 | 自然变体是当前真实缺口，不能按 ✅ 记 |
| 5 | Keep going. | 从断点续播同一项 | RESUME | ✅ 170-173 | ✅ 1859-1878 | 语音点播续播走单项（1228-1239） |

判分：第 1 轮不得默认第 1 项；第 4 轮不得切歌/退出；第 5 轮必须从断点而非开头。
知识依据：规格 3.7 第 100–116 行；holiday_dialogue.py:605-642；m31_router.c:848-909、1311-1318；app_main.c:1228-1239。

---

## 脚本使用说明

1. **先主机后板端**：主机脚本用于确认"意图设计是否正确"，板端脚本用于确认"工程是否实现"；两者结论不得互相替代。
2. **每轮只改一个变量**：同一组脚本先用 TTS 标准音，再用真人儿童录音（未来授权后），不得混用。
3. **失败也记录**：沉默、答非所问、"没听懂"、重复同一句都算失败样本，进入 `NEGATIVE_CASES.md` 同类补充。
4. **不把脚本句加入固定库**：这些句子只用于测试；若实现为了通过而硬编码，违反规格 3.6 第 98 行。
