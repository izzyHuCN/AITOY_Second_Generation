# 20 条改述：修补后静态复评（2026-12-06，第二轮）

**口径**：这是对板端候选源码的**静态复评**，不是运行结果、不是板端实测、不是儿童真声。只判断“这句话会落到哪条代码路径”，不判断 ASR 能否转对。

对照：`harness-dialogue-audit/PARAPHRASES.md` 的 20 条原句；候选 app SHA `70e6e0ef...`；QA overlay 63 主题 / 195 问。

## 结果对比

| 判定 | 修补前 | 第一轮后 | 第二轮后（静态） |
|---|---:|---:|---:|
| ✅ 有明确承接路径 | 4 | 10 | 17 |
| ◐ 有相关路径但内容/深度不足 | 8 | 4 | 3 |
| ⚠ 可能误动作/固定故事 | 3 | 1 | 0 |
| ✗ 仍落 fallback | 5 | 5 | 0 |

## 逐条

| # | 原句 | 修补前 | 第二轮路径 | 判定 | 说明 |
|---|---|---|---|---|---|
| 1 | Can I tell you about the wobbly tooth I lost today? | ✗ | `companion.share`：can i tell you → “Yes. I am listening.” | ✅ | — |
| 2 | My little brother hid my rocket under the sofa. | ✗ | `companion.share` → “What happened next?” | ✅ | 不是情绪共情，但接住 |
| 3 | I felt wobbly inside when the lights went out. | ◐ | companion：`i felt` + wobbly → scared | ✅ | 词表已补 |
| 4 | Grandma's soup smells like cinnamon and oranges. | ◐ | `companion.senses`：smells like → “What does it remind you of?” | ✅ | 感官分享不再 fallback |
| 5 | Do you think reindeer like apples? | ◐ | `companion.imagine`：do you think → “I am not sure. What do you think?” | ◐ | 不编造，但不主动展开想象 |
| 6 | Can we make up a story about a brave snail? | ⚠ | `story.boundary`：明确不能新编，只能读现成故事 | ✅ | 不再自动固定 S001 |
| 7 | I want to draw a monster with seven tiny hats. | ✗ | `companion.share` → “What happened next?” | ◐ | 接住但没问颜色/眼睛 |
| 8 | Why does my breath look like smoke outside? | ◐ | `qa.science.breath`（overlay 新条目，3 轮） | ✅ | 内容已补 |
| 9 | My friend said I run slower than a turtle. | ◐ | `companion.share` → 追问 | ◐ | 接住但不是情绪共情 |
| 10 | What should I wear if it snows on Saturday? | ✗ | `qa.everyday.clothing`（overlay 新条目，3 轮） | ✅ | 内容已补 |
| 11 | I heard a bang upstairs and I did not like it. | ✅ | companion：`i heard` + bang → scared | ✅ | — |
| 12 | Can you guess what is in my pocket? | ◐ | `game.guess`：soft/hard → big/small → guess | ✅ | 3 阶段猜谜 |
| 13 | The dog ate the corner of my puzzle. | ◐ | `companion.share` → 追问 | ✅ | — |
| 14 | Is it okay to be nervous about the school show? | ✅ | companion：`is it okay to be` + nervous | ✅ | — |
| 15 | I wish every day could be my birthday. | ⚠ | `companion.wish` → “What would your perfect day look like?” | ✅ | 不再当边界句 |
| 16 | How do fireflies make their bottoms glow? | ✗ | `qa.animals.firefly`（overlay 新条目，3 轮） | ✅ | 内容已补 |
| 17 | My cousin always wins and it makes me grumpy. | ✅ | companion：`makes me` + grumpy → angry | ✅ | 词表已补 |
| 18 | Please do not read the spooky part again. | ⚠ | 否定 + read 任意位置 → “Okay.”，不读 | ✅ | 不再误读 |
| 19 | I made a card for my teacher with a blue star. | ◐ | `companion.share` → 追问 | ✅ | — |
| 20 | What do owls do while I am asleep? | ✅ | knowledge owl | ✅ | — |

## 剩余不足（不是 fallback，而是深度/质量）

1. **分享回应仍是统一句**：#2/#7/#9/#13/#19 都回 “What happened next?” 或类似句；应按“人/物/感受”追问。
2. **#5 想象不展开**：只回 “What do you think?”，没有“我们可以一起想象”的第二句。
3. **猜谜是固定 3 阶段**：不解析孩子的答案，只按轮次推进；不是真正猜中。
4. **overlay 匹配仍是精确 + 唯一两词重叠**：本表说明“有路径”，不说明任意改述都能进。
5. **所有内容未上板、未 TTS、未儿童真声**；静态路径不等于对话通过。

## 未做

- 没有跑板端、没有 TTS 播放、没有儿童真声；ASR 是否转对未验证。
- 没有跑 20 条 × 3 次（TTS/成人/儿童）；不能据此宣称“理解”。
- 没有把 20 条原句加入固定库；上面的路径是意图/结构分支，不是逐句特判。
