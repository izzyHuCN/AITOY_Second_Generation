# A1 受限语法与域内词表方案（EN-A1-025 预备）

日期：2026-11-21
状态：补丁已生成、已在隔离副本验证；**尚未应用到 english/**，024 冻结基线未被改动。
补丁：transition-20261121/a1-grammar-001/a1_grammar.patch（9,954 B，SHA256 0D7FB839C843A9EA0EFCC479E158D7A73B3445B8F4E367F1B8171CBCDAD4C91E）。

## 0. 结论

A1 做成两层，不混在一起：

- **A1a（本补丁，可先落地）**：后解码的受限语法与域内词表。只改 Python 决策层，不改 pinned BabyTalk C、不改模型、不打开麦克风/串口/烧录。解决基础对话缺失、thank you 被误当歌名、受损节日问句、1000 标题/240 曲库的候选上限，以及 1..1000 的目录数字词。
- **A1b（等硬件到再评估）**：CTC 解码期词表/语法偏置（trie + beam）。需要改 vendor 里的 C、重编、在 S3 上实测 RTF/内存/发热；本补丁不冒充这一层。

因此这份补丁不会把“所有 ASR 错误”变对；它把**能安全接住的意图接住，接不住的仍然重问**，并让 1000 条内容在端侧有界可跑。

## 1. 这轮先修的四个真实问题

1. **thank you / thank you buddy 被误当媒体名**
   024 在 asr_final 下把 “thank you” 和 “Rock with You” 做了 bare fuzzy，返回 media.name_confirmation。这是基础对话的硬伤，必须在不播放、不误确认的前提下修掉。
2. **基础对话缺口太大**
   good night、i love you、i like you、can you sing、tell me a joke、how old are you、where are you from、are you a robot、what is your favorite color、do you like music、i am tired、i am bored、i dont know、see you、bye bye 在 024 全是 unclear/unknown；孩子第一次聊天就会撞上。
3. **what can you do 的答复过期**
   024 仍说 “animals, space, simple math”，和现役的节日、故事、BGM 能力不一致。
4. **曲库变大后的成本没有上界**
   024 的标题救援会对**所有**媒体条目逐个做声学打分；1000 故事/240 曲目在 S3 上不可接受。数字声学回退也会扫全表。目录数字词还只支持 1..99，track two hundred forty、story one thousand 解析不了。

## 2. A1a 的具体改动

补丁改 4 个文件，均在 english/：

| 文件 | 改动 | 目的 |
|---|---|---|
| hotword_spot.py | 标题候选先做文本预筛（阈值 .35），按文本分取前 48，再对这 48 个做 score_phrase；数字声学回退最多扫前 256 项；number_word 扩到 1..1000 | 给 1000 标题/240 曲目一个端侧上界；最终阈值和“只确认不播放”不变 |
| holiday_dialogue.py | 扩充闭集社交回复；hiya/heya/ello/allo/howdy 纳入问候变体；what can you do 走 social.capabilities；identity.thanks 直接回答；w/wat/wot/wha/what/wht + christmas/halloween 修复为节日 meaning 首轮 | 补基础对话；修 thank you 误确认；修受损节日问句 |
| router.py | SLEEP 增加 bye bye、bye-bye、see you、see you later、good night、goodnight；fallback 文案改成故事/歌曲/节日问题 | 让常见告别有确定动作；不再提示不存在的能力 |
| media_names.py | 新增 _word_number，支持 one thousand、<one..nine> hundred [and] <1..99>；目录数字解析先走它 | 240 首/1000 篇的编号可读 |

### 2.1 闭集社交回复（新增）

新增的整句回复（_SOCIAL_REPLIES，仅在 base 为 unknown 时命中，不执行任何播放）：

i love you、i like you、do you love me、can you sing、tell me a joke、how old are you、where are you from、are you a robot、are you real、what is your favorite color、do you like music、i am tired、i am bored、i dont know。

这些都是固定句，不生成内容，不访问网络，不改变故事/音乐状态。

### 2.2 受损节日问句

只匹配“一个残缺 wh 词 + 节日名”的整句，例如：

- w christmas → christmas.meaning.1
- wot halloween → halloween.meaning.1

不匹配 play christmas music、tell me a christmas story、christmas later 这类带播放/故事/时间词的请求，避免把“放圣诞歌”误当“解释圣诞节”。命中时带 holiday_word_repaired=True 和 original_transcript，保留可审计痕迹。

### 2.3 thank you 的修法

在 _route 的 base 之后、媒体查找之前：

    if base.answer_id=='identity.thanks' and not explicit_request:
        return self._result('speak',base.text,decision=base.answer_id)

它只拦“没有明确请求”的谢谢；thank you, play a song 仍走媒体请求。副作用是被确认状态下的 “thank you” 会回答谢谢而不是再次确认；这比把谢谢误当歌名安全。

## 3. 安全不变量

- 不新增任何“模糊匹配直接播放”的路径；fuzzy 仍只确认。
- 所有既有阈值不变：TITLE_MIN_TEXT=.55、TITLE_MIN_PER_FRAME=-.70、TITLE_MIN_MARGIN=.30、数字阈值不变。
- 预筛阈值 .35 **低于**最终 .55，因此不会因为 .35 而丢掉一个本来能通过 .55 的候选；但“前 48 名”本身是有界近似，若超过 48 个候选都达到 .55，正确项可能被挤出。这是本补丁明确接受的残余风险，只在 ASR 失败后的救援路径出现；精确名和正常查询不受影响。硬件到后可把 48 调到 64/96 再测 RTF。
- 数字声学回退最多 256 项；超过 256 的受损编号可能救不回，但精确数字路径不受影响。
- 不生成文本、不联网、不调用云 ASR/TTS。
- 不打开音频设备；验证脚本只做纯函数/路由检查。

## 4. 性能预算

PC 实测（当前机器，单次 score_phrase）：约 0.58 ms。
ASR 整句约 180 ms（PC）。

| 路径 | PC | S3 估算（10–20×） | 触发条件 |
|---|---:|---:|---|
| 48 标题声学重打分 | ≈28 ms | ≈0.28–0.56 s | 仅在 ASR 已失败、严格媒体请求、文本候选足够时 |
| 256 数字声学回退 | ≈148 ms | ≈1.5–3.0 s | 仅在文本数字完全失败、短坏数字时 |

这两个上界都只在“本来就要重问”的失败路径上；正常点播不增加成本。S3 的真实 RTF、内存和发热仍需上板实测，不能用 PC 数字代替。

## 5. 隔离验证结果

验证脚本：transition-20261121/a1-grammar-001/verification-tools/verify_a1_grammar.py
结果：**44/44 通过**，devices_opened=False，JSON 在 work/a1_verify.json。

覆盖：

- number_word 1/99/100/101/240/999/1000；0/1001 抛 ValueError。
- catalog_number：story one thousand / track two hundred forty / story nine hundred ninety nine / story one hundred and one。
- 1000 条标题的 propose 声学调用 ≤49（1 次 greedy + ≤48 候选）。
- 基础对话：hello、helo/hallo/hulo/kalo、hiya/howdy、thank you、what can you do、i love you、tell me a joke、are you a robot、i am tired、can you sing。
- 控制：good by/good night/see you/bye bye → control.sleep。
- 节日：w christmas / what is christmas → christmas.meaning.1；play christmas music → music.holiday_request。
- 媒体：track one/track eighty one → media.catalog_number；track aeion/track a tin 不误确认；play honta canifuia → media.name_confirmation；play hotel california → media.exact。
- hello tell me a story 不被问候吞掉。
- 补丁在隔离 git 副本中可用 git apply -p1 应用，四个文件与 work/new/english 哈希一致（需 core.autocrlf=false；否则行尾会变 CRLF，内容等价）。

47 条对照路由（原版 vs 补丁）只出现预期差异：what can you do、thank you、good night/see you/bye bye、w christmas、新增社交句；其余媒体/节日/算术/控制路径不变。hello tell me a story 的故事随机结果不同，是 RNG 而非逻辑差异。

## 6. 应用步骤（需用户批准）

1. 在 C:\AITOY_NEW\Second_Generation 下执行 git apply -p1 transition-20261121/a1-grammar-001/a1_grammar.patch（本目录不是 git 仓库也可用；建议先备份四个文件）。
2. 用 verify_a1_grammar.py 指向已应用的 english/ 再跑一次。
3. 新建 transition-20261121/en-a1-025/，复制 024 的 verifier 改造为 025，更新 english/run.ps1 的 -Check 目标，生成 FROZEN_RUNTIME_025.json；不要直接改 024 的冻结文件。
4. 跑 english/run.ps1 -Check，再跑既有 20 轮/15 分钟真机；未获启动指令不碰麦克风/串口/烧录。
5. 上板后优先测：int8 模型 RTF、48 标题救援耗时、256 数字回退耗时、内存峰值、发热。

## 7. 回滚

- 反向应用补丁，或从备份恢复四个文件即可；024 的冻结文件、模型、内容、TF 卡均未改动。
- 如果 025 验证发现回归，直接回退到 024 基线，不需要回滚模型。

## 8. 不在本补丁内（A1b / 后续）

- CTC trie/beam 的词表偏置（真正的解码期语法）。
- 1000 标题的完整召回率验证（需要 1000 篇实卡）。
- stary w 这类依赖声学 logits 的救援，仍由现有 hotword_spot.rescue 处理；本补丁不改变其阈值。
- one is eight 仍 unclear；这是信息丢失，不应强配。
- halloween meaning 仍 unclear；当前只修了残缺 wh 词 + 节日名，没有扩大到所有词序。
- good night 目前是关机动作；如果产品希望它先说一句 “Good night”，应在 025 里改成社交回复 + 再关机，而不是继续放 SLEEP。

## 9. 待用户决定

- 是否批准把 A1a 应用为 EN-A1-025。
- 是否接受“前 48 标题/前 256 数字”的有界近似；如果要更高召回，硬件到后上调并用实测 RTF 决定。
- 是否把 good night 改为“先回答再关机”。

## 10. 产物清单

| 产物 | 路径 |
|---|---|
| 补丁 | transition-20261121/a1-grammar-001/a1_grammar.patch |
| 改动副本 | transition-20261121/a1-grammar-001/work/new/english/ |
| 生成脚本 | transition-20261121/a1-grammar-001/work/make_a1.py |
| 验证脚本 | transition-20261121/a1-grammar-001/verification-tools/verify_a1_grammar.py |
| 验证结果 | transition-20261121/a1-grammar-001/work/a1_verify.json |
| 路由对照 | transition-20261121/a1-grammar-001/work/routes_original.json / routes_patched.json |
