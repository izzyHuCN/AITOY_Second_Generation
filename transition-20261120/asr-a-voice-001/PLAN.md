# ASR A 路线 + 多音色方案（2026-11-20）

> 状态：方案，只读调研；未改现役模型、未开麦克风/声卡/串口、未烧录。用户已选择 A（域内优化 + 受限语法/确认），B（Oído v2）留作 A 彻底优化后仍不足时的备选。

## 一、先回答：现在是不是只有一个音色？

是。当前产品链路的 TTS 只有一个固定音色：

- 模型：`en_us_e12nano`，294,642 参数，24 kHz，hop 256。
- 代码固定点：`english/holiday_cards.py:6` 的 `VOICE='en_us_e12nano'`；`english/engines.py:74` 返回 `voice:'en_us_e12nano'`；`english/holiday_runtime.py:19` 校验话术包 voice_id；`english/build_talk_prompts_002.py:16` 写入同一 voice_id。
- 所有固定提示、确认话术、故事文本、节日对话都由这一个模型在运行时合成；没有第二个可切换音色。
- ASR 模型没有“音色”概念；这里说的是 TTS 播报音色。

## 二、上游其实有多个英语音色，但能上 S3 的只有两类

sanoTTS 固定提交 `18e26b2b365bff41d211e516b0760021451438f1` 的公开资料：

| 音色 | 参数 | 采样率 | 文件量级 | 能否在 S3 上动态 TTS |
|---|---:|---:|---:|---|
| 现用 `en_us_e12nano` | 294,642 | 24 kHz | 约 340 KB int8 | 是，已实测/已用 |
| `heart-nano`（`en_us_e13b`） | 294,279 | 24 kHz | 345 KB int8 | 架构相同，最可能直接扩展；未在本项目实测 |
| `heart`（`en_us_r227f32`） | 2,271,145 | 24 kHz | 约 9.1 MB float32 | int8 质量门禁失败；float 太大，不建议 S3 动态 |
| `r7`（`en_us_r7`） | 567,008 | 24 kHz | 约 731 KB | 旧 R7 runtime，非当前 nano runtime；标量 RTF 3.69，暂不推荐 |
| `amy` / `kristin` / `hfc` / `amy-1p1m` | 1.08–1.83 M | 22.05 kHz | 5.8–6.7 MB float | 不是 nano 图，S3 上不能实时；只适合 PC 预生成 |

结论：
- **端侧“真·可切换动态音色”第一步只能做到 2 个**：现用 e12nano + heart-nano（e13b）。两者都是 294k、24k、62 符号词表，heart-nano 的 golden fixture 和 web 包都在 vendor 里。
- 想要“很多音色”，不能靠 S3 现场跑大模型；要靠 **PC 预生成音色包 + TF 播放**，或换更强硬件（不在本版）。
- 端侧多音色不增加每次合成的 arena（仍是约 84 KB 内部 RAM），但会增加 flash 占用；只有当前选中的模型参与合成。

### 2.1 固件/分区空间

当前 `transition-20261119/software-program/firmware/partitions.csv` 是草案（未编译验证）：

| 分区 | 大小 |
|---|---:|
| factory app | 2 MB |
| asr_model | 9.75 MB |
| tts_model | 384 KB |
| g2p_lex | 3.375 MB |
| storage | 448 KB |

现用 ASR int4 实际 5,991,232 B（约 5.71 MiB），分区却预留 9.75 MB，因此有约 4 MB 余量。现用 TTS 两个 blob 合计 339,680 B（175,456 + 164,224），tts_model 只剩约 53 KB，放不下第二个 345 KB 模型。

可行做法：把 `tts_model` 扩到 1 MB 左右（或单独加 `tts_voice_b` 分区），从 ASR 预留的 4 MB 余量里划；仍不需要 PSRAM 常驻。若未来改用 ASR int8（9.78 MB），余量会被吃掉，需重新算账，不能同时承诺 int8 ASR + 多音色。

## 三、推荐的多音色产品方案：双轨，不混淆

### 轨道 1：端侧动态音色（2 个，所有文本都能读）

- 保留 `en_us_e12nano` 为默认“Buddy”音色。
- 增加 `heart-nano`（e13b）为第二个端侧音色，用于“故事旁白”或“聊天音色”二选一。
- 实现要点：
  1. 把 `sanotts_model_data.c/.h` 从单份静态数组改成“模型表 + 当前索引”；两份 blob 都放 flash，运行时只把指针交给 `snt_nano_config`。
  2. 两份模型共享同一 62 符号 G2P 词表；启动时校验每份 meta 的 vocab/hop/sample_rate，不匹配就拒绝切换。
  3. 每个音色单独跑 golden fixture（corr > 0.98、rms_ratio 0.80–1.25），再测 RTF/arena；未过门禁不进固件。
  4. `voice_id` 从全局常量改为卡片 manifest 的“音色族”校验：允许 `en_us_e12nano` / `en_us_e13b`，但话术包必须标明兼容族；避免旧卡包悄悄换声。
  5. 设置项只选“Buddy 音色 / 故事音色”，不把 6 个名字全塞进玩具 UI；默认保持现音色。
- 代价：flash +345 KB；运行内存不变；切换需要重启或重新初始化 TTS（建议开机时定，不在播放中切）。
- 风险：e13b 在本项目尚未实测；必须先做 host + 板级 golden/RTF，不能只看上游参数表。

### 轨道 2：TF 预生成音色包（5–6 个，只覆盖固定内容）

- 在 PC 上用 sanoTTS 的 `amy`、`kristin`、`hfc`、`heart` 等音色，预生成：
  - 固定提示/确认/退出话术；
  - 现有 4 个故事（`lantern_path` 约 921.7 s，另外 3 个约 84–86 s，合计约 1,175 s / 19.6 min）；
  - 节日 12 组 × 4 轮话术（如全部预生成）。
- 卡上结构建议：`voices/<voice_id>/manifest.json` + 按内容 hash 命名的 WAV 分句；播放器只做“选包 + 拼句 + 有界 PCM”，不引入新解码器（继续 WAV 24k/16-bit/mono）。
- 优点：音色数量多、质量高于 294k 端侧模型、S3 零额外算力；现有 4 故事 + 话术约 0.1 GB/音色量级。
- 限制：**只能播预生成内容**；自由问答、任意故事文本仍用端侧 1 个音色。产品上要明确“故事可以选很多声音，聊天是 Buddy 的声音”，否则用户会期待聊天也换声。
- 容量：240 首 BGM 全 WAV 约 2.89 GB + 1000 篇故事文本约 0.23 GB，4 GB 卡只剩约 0.6 GB；全量 5 个音色包（每包约 0.1 GB）会接近上限。若 BGM 减到 200 首，或 BGM 改压缩，余量才够 4–6 个音色包。这个账要在内容定稿后按实际文件重算，不能先承诺“随便装”。

### 轨道 3（不推荐单独做）：变声/音高

- 对同一模型做 pitch/speed/formant 变换，能得到“高一点/低一点/机器人”的变体；成本低，但不是真正的不同说话人，儿童听感容易假。
- 只能作为轨道 1/2 的补充滤镜，不作为“多音色”主方案。

### 推荐组合

**先做轨道 1 的 heart-nano 可行性验证 + 轨道 2 的 2–3 个试听包**，让用户实际听后再决定：
- 如果用户要“聊天也能换很多声音” → 当前 S3 做不到很多；只能 2 个端侧，或换硬件/云（不符合离线）。
- 如果用户接受“故事多音色、聊天固定 Buddy” → 轨道 2 可以做到 5–6 个，且不牺牲 ASR 算力。
- 默认产品策略建议：**Buddy 固定一个音色（建立角色一致性），故事旁白可选多音色**；这比所有声音都乱换更适合 6–9 岁。

## 四、A 路线：ASR 域内优化，不是“先训练再说”

用户已选 A。结合 2026-11-19 诊断（26 条真实录音：声学不是主瓶颈；专名拼写 + 词表/匹配阈值才是），A 分三步，按杠杆排序：

### A1（先做，1–3 天，可逆）：换上游 noisy int4 + 域内词表/语法/确认

1. **先 A/B 上游 noisy 模型**：vendor 已带 `citrinet256_noisy_int4.mmrt`（5,991,232 B，SHA `39a875c9a494efa1afc51d6be7c34564d8339ffc9752b5100d830312c5995edf`）。上游公开数据：板载噪声 WER 58.1% → 42.7%，清洁 8.2% → 11.8%。不换固件接口，只换模型文件；先在本机 26 条真实录音 + 45 条 fixture 上 A/B，不直接改现役。
2. **域内词表/偏置**：把 142 个媒体名、1000 个故事标题、节日词、数字、确认词做成受限候选；解码后用“字符 + 音素 + 域切分 + margin”重打分（项目已有 R@1 10/12、R@2 12/12 的实验结果）。
3. **受限语法**：点播/控制/节日问答走模板语法；低置信不猜，进确认或重问；保持“误执行 0”。
4. **二次确认**：名称/数字/否定/多候选必须确认；确认话术单独测试，不能被 ASR 误听成 yes。

### A2（A1 不够再做，1–2 周）：儿童 + 玩具扬声器域内微调

- 用 BabyTalk 自带 `train/finetune.py`（上游 ~15 分钟 laptop GPU；CPU 约 1.5 天）在 100–300 句“6–9 岁儿童 + 玩具喇叭 + 房间噪声”录音上微调；保留 20% 留出集，不用训练句测。
- 数据要求：至少 20–30 名儿童、不同距离/背景/语速；家长同意、仅本地、不上传；同时录板载麦克风与玩具喇叭回放，避免“干净耳机数据”。
- 训练后导出 int4，跑同一批真实录音 A/B；若清洁 WER 掉太多或噪声收益 <5 个点，不替换。
- 许可：派生自 NVIDIA Citrinet（CC-BY-4.0），保留署名；不能把微调模型说成 NVIDIA 原版。

### A3（门禁）

- 目标不是“WER 好看”，是 **点播/控制意图 ≥80%、误执行 0**；儿童真实 20 轮/15 分钟另算。
- 每次模型替换都新建 EN-* 批次、冻结新 baseline；不覆盖 018–021 冻结文件。
- 不打开麦克风/声卡/串口，除非用户给本轮启动指令。

## 五、下一步建议（待用户点头）

1. **A1 只读 A/B**：把 noisy int4 复制到临时目录，用现有 26 条录音和 fixture 跑对比，输出“换/不换”的证据；不动现役运行文件。
2. **多音色试听包**：先用 PC 生成同一句 `Hello! I am ready to chat.` 的 6 个英语音色 WAV（现用 e12nano、heart-nano、amy、kristin、hfc、heart），连同 1 个故事片段，给用户试听；再决定端侧 2 个 + TF 包的产品组合。
3. 用户确认默认“Buddy”音色和“故事旁白”策略后，再开 EN-* 实现批次。

## 六、证据与路径

- 当前单音色：`english/holiday_cards.py:6`、`english/engines.py:74`、`english/holiday_runtime.py:19`、`english/build_talk_prompts_002.py:16`
- 当前模型：`english/native/sanotts-src/sanotts_model_data.h`（175,456 + 164,224 B）、`nano_q8_meta.h`
- 上游音色：`english/vendor/sanoTTS-.../README.md`、`custom_components/sanotts/const.py`、`pypkg/sanotts/tables/voices.json`、`web/voices/heartnano/meta.json`
- 上游板级数据：`english/vendor/sanoTTS-.../BOARDS.md`（e12nano RTF 0.383 Arduino / 0.185 IDF；r7 标量 3.69）
- 分区草案：`transition-20261119/software-program/firmware/partitions.csv`
- ASR 备选模型：`english/vendor/babytalk-.../models/README.md`、`models/citrinet256_noisy_int4.mmrt`
- A 诊断：`SOFTWARE_MASTER_PLAN.md` W1、`transition-20261119/software-program/asr-diagnose/ASR_DIAGNOSIS_001.md`
- 故事时长：`english/reports/holiday-content-build.json`

## 七、明确未做/未证

- 未改任何现役模型/冻结文件；未生成试听包；未实测 e13b 在 S3 上的 RTF/corr；未验证分区扩 1 MB 后固件链接；未验证预生成音色包在实卡的播放/容量；未做商用许可签字。
- 所有“可行”都是基于公开参数和当前代码结构的工程判断，必须用实机/实卡证据升级。
