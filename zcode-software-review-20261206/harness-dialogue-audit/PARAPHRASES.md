# 20 条未见改述（PARAPHRASES）

## 方法与结果

- 目的：验证玩偶是否"理解意思"，而不是"匹配固定句"；也用于发现内容库覆盖盲区。
- 拟写 20 条 6–9 岁自然英文，覆盖社交分享、情绪、节日、科普、媒体、否定等意图。
- **未见性抽检**：把 20 条整句与 5-gram 对以下 16 个文件做归一化子串匹配（小写、去标点、压缩空白，共 368,507 字符）：
  - 主机：holiday_dialogue.py、holiday_runtime.py、holiday_expansion.py、media_names.py、router.py
  - 板端：m31_router.c、m31_holiday.c、m31_companion.c、m31_content.c、m31_knowledge.c、app_main.c
  - 内容：christmas/dialogue.json、halloween/dialogue.json、common/holiday_expansion/christmas.json、common/holiday_expansion/halloween.json、common/qa/questions.json
- **结果：整句 0/20 命中；5-gram 0/20 命中**。因此可称"在这些受检文件中未见"，不能外推为"全网未见"。
- 判定口径：✅ 静态可证能接住；◐ 有相关路径但内容/轮次不足；✗ 无路径（会落 fallback）；⚠ 可能误触发；? 未能证实。

| # | 英文原句（本次拟写） | 意图 | 关键实体 | 期望回应要点 | 禁止 | 主机 | 板端 | 说明 |
|---|---|---|---|---|---|---|---|---|
| 1 | Can I tell you about the wobbly tooth I lost today? | 社交分享 | tooth / lost | 接住并追问（哪颗牙/疼不疼） | 回"没听懂" | ◐ 791-794 personal_share | ✗ fallback.unclear（1403-1411） | 板端无分享承接 |
| 2 | My little brother hid my rocket under the sofa. | 社交分享+轻微告状 | brother / rocket / sofa | 接住情绪，问"你当时什么感觉" | 说教"要分享" | ◐ | ✗ | 同上 |
| 3 | I felt wobbly inside when the lights went out. | 情绪：害怕 | wobbly / lights out | "那种感觉叫害怕"，给选择 | 否定感受 | ◐ 社交/QA | ✅ m31_companion.c:44-52 scared | "wobbly" 非词典词，考 ASR+语义 |
| 4 | Grandma's soup smells like cinnamon and oranges. | 感官分享 | soup / cinnamon / oranges | 共鸣式回应（"闻起来很暖"） | 纠正用词 | ◐ | ✗ | 板端无感官话题 |
| 5 | Do you think reindeer like apples? | 节日想象提问 | reindeer / apples | 承认"我不知道，但可以想象" | 编造事实 | ◐ 节日 groups | ◐ expansion QA | 需避免把想象说成事实 |
| 6 | Can we make up a story about a brave snail? | 故事点播（自创） | snail / brave | 接受"一起编"或说明只能读现成故事 | 假装能生成 | ✅ generic 随机（759-790） | ⚠ 命中 generic 时恒取 S001（`m31_router.c:584-592`）；本句含 about 修饰，未必命中 generic，需实测 | 板端没有"一起编"能力，最多读现成故事 |
| 7 | I want to draw a monster with seven tiny hats. | 分享/想象 | monster / hats | 好奇追问（什么颜色/几个眼睛） | 评价"画得不好" | ◐ | ✗ | — |
| 8 | Why does my breath look like smoke outside? | 科普：水汽 | breath / smoke | 适龄解释（暖空气遇冷） | 术语堆砌 | ◐ qa everyday | ◐ knowledge（无 breath 主题） | 板端 13 主题未覆盖 |
| 9 | My friend said I run slower than a turtle. | 社交/被比较 | friend / slower / turtle | 接住难过，不评价谁对 | 说"那你跑快点" | ◐ | ◐ m31_content.c C16 类 | 需区分"转述"与"求助" |
| 10 | What should I wear if it snows on Saturday? | 日常建议 | snow / Saturday / wear | 给简单建议或说"问大人" | 编造天气 | ◐ qa everyday | ✗ FIXED_KNOWLEDGE | 板端无天气/穿衣 |
| 11 | I heard a bang upstairs and I did not like it. | 情绪：害怕 | bang / upstairs | 接住+安全感（大人在附近） | 说"别怕" | ◐ | ✅ companion scared（含 not 过滤需测） | "did not like" 含 not，可能被 40-42 过滤（**风险**） |
| 12 | Can you guess what is in my pocket? | 游戏邀请 | pocket / guess | 进入猜谜互动（问大小/软硬） | 直接说"不知道" | ✗ 无 guess 触发器 | ◐ riddle 需 riddle/game 词 | 板端 1156 只认 riddle/game |
| 13 | The dog ate the corner of my puzzle. | 分享+沮丧 | dog / puzzle | 接住沮丧，问"拼图还能拼吗" | 责备狗 | ◐ | ✗ | — |
| 14 | Is it okay to be nervous about the school show? | 情绪求助 | nervous / school show | 正常化+给一个小办法 | 说"没什么好紧张" | ◐ | ✅ companion worried（44-52） | 板端有 worried 类 |
| 15 | I wish every day could be my birthday. | 愿望/想象 | wish / birthday | 共鸣式想象 | 纠正"不可能" | ⚠ 558-559 wish 守卫直接返回 base.text | ✗ 无 wish 分支 | 主机"wish"被当边界句，可能答非所问 |
| 16 | How do fireflies make their bottoms glow? | 科普：生物发光 | fireflies / glow | 适龄解释或诚实说不知道 | 编造 | ✗ qa 无 | ✗ knowledge 无 | 两端都缺 |
| 17 | My cousin always wins and it makes me grumpy. | 情绪：嫉妒/挫败 | cousin / wins / grumpy | 接住挫败，不比较 | 说"你要更努力" | ◐ | ✅ companion angry（mad/upset/frustrated；grumpy 未列，**风险**） | 情绪词表硬编码 |
| 18 | Please do not read the spooky part again. | 否定+故事控制 | spooky / read / again | 尊重"不要"，改读别的或停 | 继续读恐怖段 | ✅ 558-559（not 守卫） | ⚠ 不以 do not 开头，1053 可能不拦 → 误读 | 板端否定判定是前缀匹配 |
| 19 | I made a card for my teacher with a blue star. | 分享/自豪 | card / teacher / star | 肯定+追问细节 | 冷淡 | ◐ | ◐ social C15 teacher（需 said） | 板端 teacher 词受 blockers 限制 |
| 20 | What do owls do while I am asleep? | 科普：动物习性 | owls / asleep | 适龄解释（夜行） | 编造 | ◐ qa animals | ✅ m31_knowledge.c owl | 板端 13 主题命中 |

## 结果分析

- **分布**：✅ 4 条（#11/#14/#17/#20）、◐ 8 条（#3/#4/#5/#8/#9/#12/#13/#19）、⚠ 3 条（#6/#15/#18）、✗ 5 条（#1/#2/#7/#10/#16）。即"至少落到某个相关路径"15/20，但真正语义命中只有约 4–5 条，其余靠模块碰巧覆盖。
- **明确无路径（✗ 5 条：#1/#2/#7/#10/#16）**：集中在"社交分享""日常建议""愿望/自创"。
- **风险（⚠ 3 条：#6/#15/#18）**：都源于"硬编码词表/前缀匹配"——wish 被当边界句、generic 故事恒一首、否定必须是句首。另有 #11/#17 虽判 ✅，但依赖 not 过滤与情绪词枚举，需实测。
- **最值得补的 3 类**：① 非问题的"分享/陈述"承接（#1/#2/#13/#19）；② 情绪词表扩展（grumpy、left out、wobbly、nervous）；③ 否定识别从"句首前缀"改为"否定词 + 动作"结构（#18）。

## 使用注意

1. 这 20 条只用于测试，**不得**在验收前加入固定回答库；否则违反规格 3.6 第 98 行。
2. 板端若靠 strstr 命中个别词（如 #17 的 grumpy 未列），应在报告中记"未命中"，不能算通过。
3. 建议每条跑 3 次（标准 TTS / 成人真声 / 儿童真声），只有儿童真声那一列能作为"儿童可用性"证据；本轮均未做。
