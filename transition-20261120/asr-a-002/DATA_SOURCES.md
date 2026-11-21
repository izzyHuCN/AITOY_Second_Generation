# A2 儿童英语语音数据源调研（DATA_SOURCES）

- 任务：为二代离线 AI 玩偶（英文、美国优先、6–9 岁、玩具喇叭 + 房间噪声、现役 BabyTalk Citrinet int4 16 kHz）筛选可用于**预训练 / 域自适应 / 评估**的公开儿童英语语音数据。
- 本文性质：**只读 scout**。未下载任何大数据集、未训练、未改代码、未打开麦克风/声卡/串口；只访问了元数据页、README、论文与少量公开脚本。
- 调研时间：2026-11-20。
- 结论口径：**"免费下载" ≠ "可商用"**；只有明确写出许可或合同条款的，才在本表里给"可商用"；没有 license 的一律按"保留所有权利"处理。
- 结构化版本见同目录 SOURCES.json。

> **2026-11-20 18:2x 用户口径（重要）**：当前产品**不做商用**，允许为内部研发下载数据并训练。据此，本报告的“商用”红线需分两层读：① **非商用研究**可用的数据（如 CHILDES 的 NC-SA）可用于隔离的 research 实验，但仍须遵守“不再分发、不进入商业产品、不上传保留数据的云服务”；② **无 LICENSE** 的数据（Jibo）不会因为“不商用”自动获得授权，仍需作者书面许可；③ LDC 三件套仍需付费账号与协议，不会变成免费。训练出的权重若含 NC-SA 数据，按保守口径视为可能受 SA 约束，**只放 research 分支，不进入产品/量产**；量产前用可商用数据重训或取得授权。

---

> **2026-11-20 18:45 增补（最新，优先于下文）**
> 用户已决定：只用现有美国英语母语儿童数据，不组织自采（m03721）。据此重新核验后，**不需要自采也能启动 A2**：
> 1. **CHILDES-Aligned（新发现，最强免费 NC 路线）**：413.3 h 通用 / 282.6 h ASR-ready，310,983 条 16 kHz 片段，年龄 0;6–14;3，49 个英语 CHILDES 语料；CC BY-NC-SA 4.0；TalkBank 免费注册 + Ground Rules 后下载（音频 45 GB）；论文报告在 283 h 上微调可把 4 个域外儿童测试集平均相对 WER 降 19.5%。**必须按 child_age 过滤 6–9 岁、按 corpus 过滤 Eng-NA**；只用于 research，不得进商业产品/量产。
> 2. **MyST（LDC2021S05）**：LDC 页面 data-price-table 的 mm/nm/rl/ec 四个 variant 全为 **$0.00**（仍需登录/签协议）；473 h、8–11 岁、45% 词级转写；补 8–9 岁与大规模预训练。
> 3. **CSLU Kids（LDC2007S18）**：非会员 **$150**；1100 名 K–10，6–9 岁覆盖最好；近讲孤立词 + 1 分钟自语；补 6–7 岁声学。
> 4. **CMU Kids（LDC97S63）**：非会员 **$500 / Reduced $250**；76 名 6–11 岁、5,180 句朗读（约 9 h）；只做评估/小规模适配，不做主训练。
> 5. 付费商业备选：**Nexdata 299 h 美国儿童 5–12 岁、手机朗读、商用许可、询价**；**ELRA-S0468 50 h 美国儿童 €28,785** 过贵；DataoceanAI 年龄/价格未核实。Jibo（4–6 岁、无 LICENSE）、Pasketti（仅竞赛）仍不可用。
> 6. 结论：**“6–9 岁 + 玩具喇叭 + 房间噪声”仍无单一现成集**；最优可执行组合是 MyST + CHILDES-Aligned 6–9 子集 + CSLU Kids 6–9 子集，CMU 作评估。自采不再是阻塞项；但 NC-SA 数据只能进 research 分支，量产权重需另用可商用数据重训/授权。

> **2026-11-20 19:5x 增补（最新，优先级最高）：OCSC 俄亥俄儿童语音语料**
> 已找到并开始获取**现成美国英语 6–9 岁儿童语音**，A2 不再被 LDC 确认或 TalkBank 38.6GB 归档阻塞。
> 1. **镜像**：HuggingFace gianjaeger/Childes-OCSC-curated-speech-corpus（非 gated）。125 个文件 / 约 3.69GB；4y–9y 共 120 个 MP3；根目录 transcripts.stm 5.88MB 为 NIST STM 转写，按时间轴切分。
> 2. **源语料**：CHILDES English OCSC Corpus（Ohio Child Speech Corpus），美国俄亥俄州哥伦布市 COSI 科学博物馆半公共空间录制；303 名 4–9 岁儿童，自然交互任务，约一半场次有 Jibo 机器人；**近讲领夹麦高质量音频**；另有桌面远场低质量麦，可按需向作者申请。来源页：https://childes.talkbank.org/access/Eng-NA/OCSC.html ；DOI doi:10.21415/60TV-D669。
> 3. **6–9 岁可用量**：从 STM 解析出 **37,983 条 CHI 儿童话语 / 28.63 小时**儿童语音；80 个文件（6y/7y/8y/9y 各 20 个；7019 无对应 MP3，下载时跳过）。音频为 44.1kHz 单声道 MP3 128kbps，需转 16kHz 单声道。
> 4. **许可**：继承 CHILDES/TalkBank，**CC BY-NC-SA 4.0，仅非商用研究**；不得再分发音频/转写，不得上传到会保留数据的云服务；训练出的权重只放 research 分支，不进入商业产品/量产。必须引用 Wagner et al. (2025), Speech Communication 170, 103206 及 TalkBank/MacWhinney。用户已确认当前产品不做商用，故可用于 A2 研究。
> 5. **匹配度**：年龄 6–9 岁、美国英语、自然任务（非朗读）三项都对；但场景是博物馆实验室 + 领夹近讲，**不是玩具喇叭 0.5–2m 远场 + 房间混响**。用法：A2 域自适应/预训练，配合玩具喇叭实际录音做目标域校准；不能宣称已覆盖玩具远场。
> 6. **已落地**：transition-20261120/asr-a-002/data/ocsc/ 下已有 transcripts.stm（SHA256 0d0e586bd3a8353564394f81f86d1cf6f19d15d7b02b0d6d5943b7cd1e9921c8）、README.md 和 6y/6001.mp3 样例（34,752,600B，2171.96s，SHA256 eb7fb01df753eaaf908c88cc3aceed9c1c76ebd9813d826a533399907f977f2c）；6–9 岁 79 个 MP3 已下载完成（2,687,698,409B，缺 7019），SHA256SUMS.txt 与 DOWNLOAD_MANIFEST.json 已生成。
> 7. **结论修订**：A2 主数据改为 **OCSC 6–9 子集（28.6h 儿童语音）**；LDC MyST/CSLU 与 CHILDES-Aligned 降为可选扩量/对照，不再是启动前提。仍不组织自采；仍按 speaker 划分 train/dev/test，避免同一儿童泄漏。
> 8. **pilot 基线（2026-11-20 20:00）**：现役 BabyTalk int4 在 120 条 OCSC CHI（6/7/8/9 各 30，258.2s）上零样本 WER **0.869**（218 错/251 词），整句正确 7/120，空输出 24；6y 0.985、7y 0.824、8y 0.838、9y 0.814。说明真实儿童近讲上仍有巨大差距，A2 微调有明确收益空间。报告 pilot/BASELINE.md，明细 pilot/baseline_results.json。
> 9. **训练集已就绪**：all_manifest.jsonl 32,560 条 CHI（0.8–7.5s），按 file=speaker 划分 train 26,623 条/19.25h/63 files、dev 3,197/2.27h/8、test 2,740/2.08h/8；wav16/ 已转 16 kHz。详见 data/ocsc/README_DATASET.md。

## 0. 一句话结论（2026-11-20 上午版，部分已被 18:45 增补修订）

1. **公开数据里没有"玩具喇叭 + 房间噪声 + 6–9 岁"的现成域内语料**。全部候选要么近讲/头戴麦（MyST、CSLU、CMU），要么课堂机器人（Jibo），要么朗读/L2（speechocean762），要么许可禁止商用（CHILDES）。
2. **真正能合法用于商用微调的只有三个**：MyST（LDC，README 明确允许 research + commercial 分发）、CSLU Kids（LDC，需签 CSLU 协议）、CMU Kids（LDC，需签协议）——三者都要**付费 + 签合同**，具体金额需登录 LDC 账户才能看到。
3. **免费且许可干净**的只有 speechocean762（CC BY 4.0，但 L2 中国口音、朗读、一半成人）与 Common Voice（CC0，但年龄只到 "<19" 粗档，且 2026 起已从 HuggingFace 下架、改由 Mozilla Data Collective 分发）。
4. **CHILDES/TalkBank、Jibo Kids、HuggingFace 上无 license 的"儿童语音"数据集都不能用于商用模型**；Jibo 连 LICENSE 文件都没有，属默认版权保留。
5. A2 的 100–300 句域内录音**无法被任何公开数据替代**：公开数据只能做预训练初始化、对照基线和文本/词表参考；域自适应必须靠自采。

---

## 1. 候选数据集总表

| # | 名称 | 许可 / 商用 | 规模 | 年龄 | 语言 / 口音 | 采样率 | 设备 / 场景 | 获取方式 | A2 适配 |
|---|------|------------|------|------|------------|--------|------------|----------|---------|
| 1 | MyST Children's Conversational Speech (LDC2021S05) | LDC MyST 协议；README 允许 research **and commercial** | 473 h，1371 人，227,567 utterances（约 45% 有词级转写） | 3–5 年级，约 8–11 岁 | 美式英语 | 16 kHz | 课堂 1:1 辅导，噪声抑制近讲麦，学生按键说话 | LDC 付费 + 签协议 | **最佳预训练/对照**；域仍不匹配 |
| 2 | CSLU Kids' Speech v1.1 (LDC2007S18) | CSLU 协议（LDC 付费） | 1100 人，约 8–10 min/人，约 1,017 文件 | K–10（约 5–16 岁），每岁约 100 人 | 美式英语 | 16 kHz, 16 bit | SoundBlaster 16 + 头戴麦，孤立词+数字串+1 分钟自语 | LDC 付费 + 签协议 | 年龄覆盖好，可做**儿童声学先验**；近讲 |
| 3 | CMU Kids Corpus (LDC97S63) | CMU Kids Individual/Organization Agreement（LDC 付费） | 76 人，5,180 句朗读 | 6–11 岁 | 美式英语（含匹兹堡口音） | 16 kHz 单声道 | 1995/96 现场录音，朗读 Weekly Reader 句子 | LDC 付费 + 签协议 | 免费替代品少，可做**朗读域基线** |
| 4 | OGI Kids' Speech Corpus | 见 CSLU Kids（同源）；Harvard Dataverse 版本许可未核实 | 与 CSLU Kids 高度重叠 | 5–16 岁 | 美式英语 | 16 kHz | 同 CSLU | Dataverse 受限 / LDC | 与 #2 重复，**不必重复采购** |
| 5 | speechocean762 (OpenSLR SLR101) | **CC BY 4.0**，论文明确可商用 | 5,000 句，250 人（约一半儿童），5 位专家打分 | 儿童+成人混合 | 英语（中国 L1 口音） | 16 kHz | 近讲朗读 + 发音评分标注 | **免费直接下载**（约 520 MB） | 许可最干净；**口音/朗读不匹配**，只做鲁棒性对照 |
| 6 | JIBO Kids Corpus | **无 LICENSE**（GitHub 无 license = 保留所有权利） | 110 人，383 wav | pre-K–1 年级（约 4–6 岁） | 美式英语 | 16 kHz | Jibo 社交机器人课堂互动，远场 | GitHub Releases / Zenodo 免费 | **法律上不可商用**；仅内部研究对照 |
| 7 | CHILDES / TalkBank | **CC BY-NC-SA 4.0**（Ground Rules 明确禁止进商业产品/LLM） | 数百 corpus，文本为主，媒体分散 | 0–12 岁不等 | 多语（含英语） | 各异（多为 16–44.1 kHz） | 亲子/临床/课堂，录音质量差异极大 | 免费注册 | **不可训练**；只能读转写规范/词表 |
| 8 | Common Voice（Mozilla） | **CC0** | 英语数百小时（v27 英语包） | 自报，**最小档 "<19"** | 多口音（含美音） | 32/48 kHz 源，发布常 16 kHz | 众包网页/手机麦，家庭环境 | 2026 起经 **Mozilla Data Collective**（HF 镜像已清空） | 唯一许可无争议的大语料；**无法筛 6–9 岁**，儿童占比低 |
| 9 | LibriSpeech | CC BY 4.0 | 960 h | 成人 | 美式英语 | 16 kHz | 有声书朗读，近讲 | 免费 | **成人基线**，非儿童 |
| 10 | MLS (Multilingual LibriSpeech) | CC BY 4.0 | 英语约 44,000 h | 成人 | 多语 | 16 kHz | 有声书朗读 | 免费 | 成人基线/语言模型 |
| 11 | 数据堂（Datatang）儿童语音（CSDN 推广） | **商业售卖，无公开许可** | 声称中国儿童 3500 h、美国儿童 200+ 人×350 句、英国 200+ 人 | 3–14 岁分档 | 中/英/韩 | 未公开 | "高保真麦克风"，人工转写 | 询价购买 | **不可用于开源/可复现流程**；预算与合同成本高 |
| 12 | Nexdata 美国/英国儿童语音 | 商业售卖，GitHub 无 license | 50 h / 55 h | 儿童 | 美音/英音 | 未公开 | 麦克风近讲 | 询价 | 同上，商业采购 |
| 13 | HF: TomRoma/Child_Speech_dataset_Whisper | **无 license 标注** | 1810 train / 445 test | 未注明 | 英语 | 16 kHz | 未注明（疑为公开集二次切分） | HF 下载 | 来源不明，**不可商用** |
| 14 | HF: ltuncay/chime-speechocean762-child-subset | 声称派生自 speechocean762，**卡片自述非科学基准** | 2440 条 / 122 说话人 | 标注 1–17 岁（与官方矛盾） | 英语（L2） | 16 kHz | 同 speechocean762 | HF 下载 | **二手重打包，不要用** |
| 15 | Kaggle 相关"children speech"镜像 | 多为转载，许可随上传者 | 不等 | 不等 | 不等 | 不等 | 不等 | 需登录 | 溯源困难，**不建议** |

> 说明：LDC 三个数据集的**具体价格在本环境不可得**——catalog 页面只显示 "View Fees / Login for the applicable fee"，www.ldc.upenn.edu 被 Cloudflare 安全验证拦截，且本 scout 无 LDC 账号。预算请按"需询价 + 机构协议"处理，不要按"免费学术数据"排期。

---

## 2. 逐条核验详情

### 2.1 MyST Children's Conversational Speech（LDC2021S05）★首选预训练

- URL：https://catalog.ldc.upenn.edu/LDC2021S05 ；论文 https://arxiv.org/abs/2309.13347
- 许可：LDC 目录标注 "MyST Children's Conversational Speech Agreement"；**数据 README 写明经 IRB 与 WestEd 审核、有家长同意与学生同意，且 "distributed for both research and commercial use"**。这是本清单里唯一在文档层面明确盖章"可商用"的儿童英语语料。但**分发仍受 LDC 合同约束**，签约前不要假设可自由再分发。
- 规模：473 小时、1,371 名学生、10,496 个 session、227,567 条 utterance；Phase I（3–5 年级，421 人，109 h，全转写）+ Phase II（4–5 年级，950 人，364 h，其中 115 h 有转写）。约 45% 有词级转写。
- 年龄：3–5 年级 ≈ 8–11 岁。**比 A2 目标 6–9 岁偏大**，低龄端覆盖弱。
- 语言：美式英语，科学辅导对话（"My Science Tutor"），词汇偏课堂/科学。
- 采样率/设备：16 kHz；**噪声抑制麦克风、近讲、学生按住空格键说话**——和"玩具喇叭 0.5–2 m 远场 + 房间混响"完全不同域。
- 转写：词级转写 + BLI 发音词典 + 转写指南（在 LDC docs 包内）；分区保证同一学生只出现在 train/dev/test 之一（**说话人泄漏已处理**，这点比多数 HF 数据集好）。
- 获取：LDC 付费 + 签协议，需机构邮箱/会员身份。
- 坑：① 论文页面的 CC BY-NC-SA 4.0 是**论文**许可，不是数据许可，别混用；② 课堂按键说话导致停顿/静音比例高，直接混进训练会改变端点行为；③ 儿童科学词汇与玩偶玩具词汇重叠低。

### 2.2 CSLU Kids' Speech v1.1（LDC2007S18）

- URL：https://catalog.ldc.upenn.edu/LDC2007S18
- 许可：CSLU Agreement（LDC 付费签署）。**协议正文未能取得**（PDF 为 CID 字体，本机无 pypdf / 无文本层），商用条款需签约时逐条确认。
- 规模：1,100 名儿童，K–10 每个年龄段约 100 人；每人约 60 项（200 个孤立词 + 10 个数字串 + 约 1 分钟自发语音），每人 8–10 分钟，1,017 个文件。
- 年龄：约 5–16 岁。**6–9 岁覆盖优于 MyST**（每年约 100 人）。
- 采样率/设备：16 bit / 16 kHz；SoundBlaster 16 PnP 声卡 + 头戴麦克风，**近讲、安静房间**。
- 转写：词级；含孤立词，适合做**关键词/唤醒词**评估，不适合连续语句 LM。
- 坑：孤立词占比高；数字串转写规范（"one two three" vs "123"）需与 BabyTalk 词表对齐；自发语音段质量参差。

### 2.3 CMU Kids Corpus（LDC97S63）

- URL：https://catalog.ldc.upenn.edu/LDC97S63
- 许可：CMU Kids Corpus Individual / Organization Agreement（LDC 付费）。
- 规模：76 名儿童（24 男 / 52 女），5,180 条朗读句；SUM95 子集 44 人 3,333 句 + FP 32 人 1,847 句。
- 年龄：6–11 岁（1–3 年级，另有 1 名 11 岁 6 年级）。
- 采样率/设备：16 kHz 单声道，1995/1996 匹兹堡现场录音。
- 坑：**朗读**、句式为 Weekly Reader 课文；含明显匹兹堡口音；年份久、录音带宽与今日玩具麦差异大；仅 76 人，做测试集都偏小。

### 2.4 OGI Kids' Speech Corpus

- 论文：Shobaki, Hosom & Cole, ICSLP 2000（https://www.isca-archive.org/icslp_2000/shobaki00_icslp.pdf ，本环境抓取为空）。
- 关系：**CSLU Kids 即 OGI Kids 的后续/同源发布**，不要重复采购。
- Harvard Dataverse 条目："Oregon Health and Science University #0681-G Kids' Speech v1.1 Corpus"，DOI https://doi.org/10.7910/DVN/UDZZHP 。页面有 JS 验证，**许可与访问条件未核实**，默认按受限处理。

### 2.5 speechocean762（OpenSLR SLR101）★许可最干净

- URL：https://www.openslr.org/101/ ；论文 https://arxiv.org/abs/2110.00270
- 许可：**CC BY 4.0**（OpenSLR info.txt 明确）；论文写明可自由用于商业与非商业用途。
- 规模：5,000 条英语朗读，250 名说话人（"half of the speakers are children"），5 位专家做句/词/音素级发音评分。
- 采样率：16 kHz。
- 坑：① **中国 L1 口音的英语**，不是美音母语儿童；② 朗读、近讲、安静环境；③ 儿童与成人混在一起，需按 speaker 元数据筛；④ 句子来自固定文本，词汇与玩偶对话差很远。
- 用法：**只做口音鲁棒性/发音评分的对照**，不要当儿童声学主训练集。

### 2.6 JIBO Kids Corpus

- URL：https://github.com/balaji1312/Jibo_Kids ；论文 JASA Express Letters 2024。
- 许可：**仓库无 LICENSE，GitHub API 返回 no-license** → 默认保留所有权利，**不可商用、不可再分发**。要用必须书面联系作者。
- 规模：110 名 pre-K 到 1 年级儿童（约 4–6 岁），383 个 wav，16 kHz，词级转写。
- 场景：Jibo 机器人在课堂与儿童互动，**远场**，这一点比 MyST/CSLU 更接近玩偶场景；但**年龄偏小（4–6 岁）**，且设备是机器人麦克风阵列。
- 衍生：DrivenData "On Top of Pasketti: Children's Speech Recognition Challenge" 基于它做了公开转写与基准（https://kidsasr.drivendata.org/ ，本环境抓取超时），比赛代码 MIT。
- **用途边界**：只能做内部研究对照/预训练实验，不能进商用模型。

### 2.7 CHILDES / TalkBank

- URL：https://childes.talkbank.org/ ；Ground Rules https://talkbank.org/share/rules.html
- 许可：除特别注明外 **CC BY-NC-SA 4.0**；Ground Rules 原文明确 "precludes the incorporation of the data in commercial products, including systems such as large language models"。注册商业企业可用于算法开发，但**数据不得进入模型**；媒体材料不得再分发，需逐案许可；不得上传到会保留数据的云服务。
- 结论：**A2 商用玩偶不可用**（连微调都不行）。只能：读它的转写规范、词表、儿童语言发展统计，做设计参考。
- 坑：CSDN 教程教 wget -e robots=off 批量抓 media，这与站点条款冲突；且 CHILDES 的 media 授权是逐 corpus 的。

### 2.8 Common Voice

- URL：https://commonvoice.mozilla.org/en/datasets ；2026 起主分发在 **Mozilla Data Collective**。
- 许可：**CC0**（英语包标注 CC0-1.0），可商用、可再分发。
- 年龄：**自报、可选**；发布 TSV 的 age 字段只有粗档（"<19"、"19-29"、"30-39" … 共 9 档），**无法筛出 6–9 岁**；且填报率低（大量记录 age 为空）。多位使用者证实早期曾含精确年龄、后来改为区间。
- 采样率：众包网页/手机录音，源多为 32/48 kHz，发布常转 16 kHz；家庭环境、麦质不一。
- 坑：① **HF 上的 common_voice_17_0 仓库已被清空**（只剩 README，提示改用 Mozilla Data Collective），老脚本/老镜像会 404；② 儿童占比低且年龄不可筛；③ 同一 client_id 可能对应多人。

### 2.9 成人基线（仅对照）

| 数据集 | 许可 | 规模 | 说明 |
|---|---|---|---|
| LibriSpeech | CC BY 4.0 | 960 h | 有声书朗读，成人，16 kHz；做"成人 vs 儿童"WER 落差基线 |
| MLS | CC BY 4.0 | 英语约 44k h | 多语有声书；仅用于 LM/声学预训练对照 |
| TED-LIUM | CC BY-NC-ND | 约 200 h | **ND 禁止派生**，不适合微调 |

### 2.10 商业数据（数据堂 / Nexdata）

- 数据堂 CSDN 官方账号文章：https://blog.csdn.net/weixin_44532659/article/details/125079578 （2023-03-31，原创，文章 CC 4.0 BY-SA）。
  - 声称：儿童语音近 4000 h；中国儿童 3500 h / 6–12 岁 / 约 1 万人 / 句准 97%；中国儿童说英语（3–5 岁 + 6–14 岁）；"美国儿童语音数据集" 200 余名美国本地儿童、每人 350 句、平均句长 4.5 词、重复 2.1 次、高保真麦克风、人工转写句准 95%；英国儿童 200 余人；韩国 1500 人 6–15 岁。
  - **关键问题**：全部为商业售卖，**无价格公开、无许可证文本、无可下载样本**；不能进开源流程，也不能验证转写规范。
- Nexdata：GitHub 组织 https://github.com/Nexdata-AI ，50-Hours-American-Children-Speech-Data-by-Microphone、55-Hours-British-Children-Speech-Data-by-Microphone 两个仓库**无 LICENSE**，只是产品目录，实际数据需付费。
- 结论：**只有预算充足且能接受"黑盒交付"时才考虑**；对 A2 的 100–300 句目标，自采更便宜可控。

---

## 3. 许可证红线（必须标红）

| 数据集 | 红线 | 能否微调 | 能否商用 |
|---|---|---|---|
| CHILDES / TalkBank | CC BY-NC-SA 4.0 + Ground Rules 明确禁止进商业产品 | ❌ | ❌ |
| Jibo Kids | 无 LICENSE = 保留所有权利 | 需作者书面许可 | ❌ |
| TED-LIUM | CC BY-NC-ND | ❌（ND 禁派生） | ❌ |
| LDC 三件套 | 需签 LDC/CSLU/CMU 协议 + 付费 | ✅（签约后） | ✅（MyST 文档明确；另两个需看协议） |
| speechocean762 | CC BY 4.0 | ✅ | ✅（需署名） |
| Common Voice | CC0 | ✅ | ✅ |
| LibriSpeech / MLS | CC BY 4.0 | ✅（成人） | ✅（需署名） |
| HF 无 license 数据集 | 默认版权保留 | ❌ | ❌ |
| 数据堂 / Nexdata | 商业合同 | 视合同 | 视合同 |

**通用提醒**：
- CC BY-NC-SA 的 SA 具有传染性，衍生模型/权重的许可状态在司法上未定，**商用产品一律回避**。
- "论文是 CC BY" ≠ "数据是 CC BY"（MyST 就是典型）。
- 转载者标 CC 4.0 BY-SA 只覆盖**文章**，不覆盖数据。

---

## 4. 域匹配分析（为什么公开数据救不了 A2）

| 维度 | 公开数据典型值 | A2 目标域 | 差距 |
|---|---|---|---|
| 麦克风距离 | 近讲/头戴（5–30 cm） | 玩具喇叭 0.5–2 m | 远场混响、高频衰减、SNR 低 10–20 dB |
| 房间 | 安静教室/实验室 | 家庭客厅/卧室，电视与多人说话 | 噪声类型完全不同 |
| 说话方式 | 朗读 / 按键说话 / 孤立词 | 自然短句、玩偶唤醒后对话 | 停顿、重音、语速不同 |
| 年龄 | 8–11（MyST）、5–16（CSLU）、4–6（Jibo） | **6–9 岁** | 只有 CSLU 部分覆盖 |
| 采样率 | 16 kHz（多数） | 16 kHz | ✅ 一致 |
| 口音 | 美音为主（MyST/CSLU/CMU/Jibo） | 美国优先 | ✅ |
| 转写规范 | 大小写/标点/数字各集不同 | BabyTalk 词表（需统一小写、去标点、数字转词） | 需重规范化 |
| 词汇 | 科学辅导、Weekly Reader、孤立词 | 玩具/颜色/动物/日常指令 | 重叠低 |

**结论**：公开数据可用于（a）初始化/预训练；（b）建立"成人 vs 儿童"WER 落差基线；（c）学习转写规范。**不能**替代域内录音，也不能用来宣称"已适配玩具喇叭"。

---

## 5. CSDN / Gitee / HuggingFace 踩坑记录

### 5.1 CSDN

1. **厂商营销稿冒充"数据集介绍"**
   - 例：https://blog.csdn.net/weixin_44532659/article/details/125079578 （数据堂官方账号）。全文是产品目录：规模、精度、语种都写了，**没有价格、没有许可证、没有下载入口**。文章底部 CC 4.0 BY-SA 是**文章**许可，不是数据许可。此类文章容易被二次转载成"免费儿童语音数据集"。
2. **教程只教下载、不提许可**
   - 例：https://blog.csdn.net/qq_49863991/article/details/127474622 （TalkBank-CHILDES 数据下载指南）。正文教两种方式：Chrome 插件 Multi-File Downloader 批量下 media；或 wget -e robots=off -R "index.html*" -N -nH -l inf -r --no-parent https://media.talkbank.org/childes/... 。
   - 问题：① **完全没提 CHILDES 是 CC BY-NC-SA、禁止商用、media 不得再分发**；② -e robots=off 是**绕过 robots.txt**，与站点条款冲突；③ 文章写于 2022 年，media 路径与插件可用性均可能过期。
3. **常见失效模式（本次抽样观察 + 社区共性）**
   - 百度网盘链接失效/需提取码/需关注公众号；CSDN 下载区需积分或 VIP。
   - 转载未授权：同一篇文章多处复制，原始出处丢失，数据来源无法追溯。
   - 标签错误：把 speechocean762（L2 成人+儿童混合、朗读）写成"儿童母语语音"；把 LibriSpeech 切片标成 "kids"。
   - 过期链接：LDC/OpenSLR 直链改版后 404，文章仍保留旧 URL。
4. **对 A2 的建议**：CSDN 只用于"知道有这个东西"，**一切以原始发布方（LDC/OpenSLR/TalkBank/HF 官方仓库）为准**；任何二手网盘一律不用。

### 5.2 Gitee

- 站内搜索 "儿童语音" 约 **186 个结果，全部是应用/产品项目**（AI 英语口语陪练、儿童心理评估、识字游戏、离线儿童英语对话 App 等），**没有一个是可用的儿童语音数据集或数据准备脚本**。
- 代表：Microboa/hi-kid（离线儿童英语口语练习，本地 ASR+LLM+TTS）、PrivaGlot-app/PrivaGlot（儿童英语陪练，但走云端 ASR）。
- 坑：① Gitee 的 license 统计（MIT 48 个等）只覆盖**代码**，不覆盖数据；② 这类项目多数调用云端 ASR，与"完全离线玩偶"目标不同，不能直接复用；③ 中文项目名下的"儿童语音"通常指**中文**儿童语音。
- 结论：**Gitee 对 A2 数据无贡献**，只在工程实现上可参考 hi-kid 的离线管线思路。

### 5.3 HuggingFace

- 直连 huggingface.co 在本环境超时；hf-mirror.com 可用。镜像 API 能查元数据，但**镜像的 license 字段经常为空**。
- 已核验的具体坑：
  - mozilla-foundation/common_voice_17_0：仓库**已清空**（siblings 只剩 .gitattributes 与 README.md，usedStorage: 0），卡片提示改用 Mozilla Data Collective。任何指向 HF 的 Common Voice 下载脚本都会失败。
  - ltuncay/chime-speechocean762-child-subset：自称 speechocean762 儿童子集，但卡片自述 "not a scientifically admitted benchmark"，年龄标 1–17 岁，与官方"250 人、约一半儿童"矛盾 → **不可信**。
  - TomRoma/Child_Speech_dataset_Whisper：1810/445 划分，**无 license、无来源说明**，疑似二次切分。
  - MagicLuke/yt-kids-child-speech-cls：YouTube 抓取的儿童语音分类数据，license "other"，**版权与儿童隐私双重风险**。
  - 多个 *-child-tts-* / enni-child-speech-synthesis：**TTS 合成**，不是真实儿童录音，不能当声学数据。
- 通用规则：**没有 license 字段 = 不能用**；有 license 也要看是否 cc-by-nc；数据集卡片里的 "child" 不等于目标年龄段。

### 5.4 GitHub

- drivendataorg/on-top-of-pasketti（MIT）：Pasketti 挑战赛方案，可参考儿童 ASR 训练技巧；数据本身仍受 Jibo 许可约束。
- monomest/Kaldi_myST、monomest/Kaldi_CU：MyST / CU Kids 的 Kaldi 数据准备脚本，**仓库无 license**；脚本可用作格式参考，但数据仍需 LDC 授权。
- flageval-baai/ChildMandarin：普通话 3–5 岁，与英文目标无关。
- C3Imaging/childASR_w2v2、balaji1312/CHSER：儿童 ASR 微调/纠错参考实现。
- KodaliRadha/Children-Speech-Datasets：声称 3000 条 7–10 岁，**来源不明、无 license** → 不用。

---

## 6. A2 数据方案建议

### 6.1 采购/申请优先级

| 优先级 | 动作 | 目的 | 预算/时间 |
|---|---|---|---|
| P0 | 自采 100–300 句域内录音（见 6.2） | 唯一能匹配玩具喇叭+噪声的数据 | 2–3 周，主要是排期与同意书 |
| P1 | 申请 MyST（LDC2021S05） | 儿童声学预训练/初始化，文档明确可商用 | 需询价 + 签协议，2–6 周 |
| P2 | 下载 speechocean762（CC BY 4.0） | 许可干净的对照集，验证口音鲁棒性 | 免费，当天 |
| P3 | 评估 Common Voice 英语包 | 大规模基线/语言侧统计 | 免费，需过 Mozilla Data Collective 流程 |
| P4 | CSLU Kids（如预算允许） | 补 6–9 岁年龄段覆盖 | 需询价 + 签协议 |
| 跳过 | CMU Kids（仅 76 人、朗读、老录音） | 边际收益低 | — |
| 禁止 | CHILDES、Jibo、HF 无 license 集、网盘转载 | 法律风险 | — |

### 6.2 100–300 句域内录音采集协议（草案）

**目标**：让 A2 的评估/微调数据在"麦克风距离、房间、噪声、年龄、说话方式"五个维度上与产品一致。

1. **受试者**
   - 20–30 名儿童，6–9 岁（每年 5–8 人），男女各半；美国英语母语或近母语。
   - 每人 8–12 句，总计 200–300 句；**同一儿童不跨 train/test**（按 speaker 划分，test 留 20%，即 4–6 名儿童）。
   - 排除：听力/言语障碍、当天感冒变声（记录在 metadata）。
2. **设备与距离**
   - 录音机：16 kHz / 16-bit / 单声道 WAV，**与玩具同型号麦克风或同灵敏度**；同时用干净参考麦（USB）录一份做对齐。
   - 距离三档：**0.3 m（近）、1.0 m（主用）、2.0 m（远场压力测试）**，每档同一批句子重复。
   - 玩具喇叭外放路径也要录：**先用 TTS 合成句经玩具喇叭播放再录回**，得到"喇叭频响"参考（不涉及儿童）。
3. **房间与噪声**
   - 至少 3 类房间：小卧室（混响短）、客厅（中）、有硬墙的房间（混响长）。
   - 噪声分层：安静（<35 dBA）、电视/音乐（45–55 dBA）、多人说话（babble，50–60 dBA）；每类至少 1/3 句子。
   - 记录每个 take 的 **房间、距离、噪声类型、估计 SNR**（手机 App 测 dBA 即可）。
4. **说话方式**
   - 自然短句 + 唤醒词 + 玩具指令（"Hello Buddy"、"play a story"、"what color is it"），**不要朗读腔**；允许儿童重说，但只保留自然版本并标记。
   - 每句录 2 次，用于测稳定性；不要求儿童刻意放慢。
5. **文案与转写**
   - 文本：小写、无标点、数字写成英文词（"three" 不是 "3"）、缩写展开（"can't" → "cannot" 或按 BabyTalk 词表定）；与 BabyTalk 现有词表对齐后再定稿。
   - 转写：人工逐句转写 + 第二人复核；标注非语音（笑声、咳嗽、玩具声）；保留原始 WAV，不裁剪（裁剪在训练脚本里做）。
   - 每条记录：subject_id, age, gender, room, distance, noise_type, snr_db, sentence_id, take, transcript, duration, device。
6. **隐私与合规**
   - **书面家长/监护人同意 + 儿童口头同意**；同意书明确：仅用于本产品语音模型训练与评估、不公开发布原始录音、可随时撤回并删除。
   - 文件名用匿名 ID（如 S07_003_t2.wav），**不含姓名/生日/学校**；人脸/视频不采集。
   - 数据只存本机加密目录，不上传云盘、不进公开仓库；项目结束后按同意书期限删除。
   - 若面向美国市场：注意 COPPA（13 岁以下儿童数据）与各州生物特征/录音同意法；欧盟则涉 GDPR-K。**合规结论需法务确认，本文不构成法律意见**。
7. **质量控制**
   - 录制前用 1 kHz 校准音或已知电平信号确认增益；每 session 抽查 10% 回放。
   - 拒绝：削波（> -1 dBFS）、直流偏移、明显空调啸叫。
   - 最终产出：audio/（WAV）、metadata.csv、transcripts.txt、consent/（扫描件，加密）。

### 6.3 预算/时间/法律门禁

- **时间**：同意书与招募 1–2 周；录制 1 周；转写复核 3–5 天；合计约 3 周。
- **预算**（仅列科目，不报价）：受试者礼券、录音设备/玩具样机、转写人工、法务审阅同意书、LDC 数据集询价。
- **法律门禁（Go/No-Go）**：
  1. 同意书是否覆盖"训练商用语音模型"？（必须明确写）
  2. 是否允许保存原始录音及保存期限？
  3. 是否允许派生特征/模型权重商用？
  4. 跨境传输（如团队在境内、受试者在美）是否合规？
  5. LDC 协议是否允许将数据用于**产品化模型**（不只是研究）？
  - 任一项为"否/不明"→ 该数据不得进入训练集。

### 6.4 微调策略提示（不执行，仅建议）

- 100–300 句对 Citrinet 微调**极易过拟合**：建议 (a) 只做**评估集**先量化域落差；(b) 若微调，冻结大部分编码层、低 LR、强增强（速度 0.9–1.1、音量、RIR 混响、babble 噪声）；(c) 用 MyST/CSLU 做预训练初始化，再用域内数据做轻量适配；(d) 必须保留**按说话人划分**的留出集，禁止句级随机划分。

---

## 7. "看起来可用、实际不能用"清单

| 数据/说法 | 为什么不能用 |
|---|---|
| CHILDES 全库（含英语儿童语料） | CC BY-NC-SA，Ground Rules 明确禁止进入商业产品与 LLM |
| Jibo Kids Corpus | 无 LICENSE，默认保留所有权利 |
| HF 上各种 child-speech 无 license 数据集 | 来源不明 + 无授权，商用即侵权 |
| ltuncay/chime-speechocean762-child-subset | 二手重打包，卡片自相矛盾，非官方基准 |
| MagicLuke/yt-kids-child-speech-cls | YouTube 抓取，版权 + 儿童隐私双风险 |
| 各类 child-tts-* 合成数据 | 是 TTS 输出，不是真实儿童语音，会引入合成伪影 |
| CSDN/网盘"儿童语音数据集"打包 | 无法溯源、无许可、链接多失效 |
| 数据堂/Nexdata 宣传页 | 商业售卖，无公开许可与样本，不能进可复现流程 |
| Common Voice "儿童子集" | age 只有 "<19" 粗档，无法筛 6–9 岁，且儿童占比低 |
| 把 speechocean762 当"母语儿童语料" | 它是中国 L1 口音、朗读、儿童+成人混合 |
| 用 LibriSpeech/MLS 微调后宣称"儿童适配" | 全成人朗读，域差距最大 |

---

## 8. 未完成核验 / 后续动作

1. **LDC 三个数据集的具体价格与合同条款**：需 LDC 账号登录，本环境被 Cloudflare 拦截且无账号。建议由有机构身份的人登录 catalog.ldc.upenn.edu 取 "View Fees"。
2. **CSLU Kids / CMU Kids 协议正文**：PDF 为 CID 字体、本机无 PDF 文本库；签约前需人工阅读，重点看 "commercial use" 与 "redistribution" 两条。
3. **OGI Kids 的 Dataverse 许可**：页面 JS 验证，未取得条款。
4. **Common Voice 27.0 英语包的确切小时数与儿童占比**：需在 Mozilla Data Collective 登录后查；当前只能确认许可 CC0 与 age 分档。
5. **Kaggle**：搜索页需登录/JS 渲染，本次未取得可核验的儿童英语条目；按"镜像/转载为主"处理，不建议作为来源。
6. **MyST 转写指南原文**：在 LDC docs 包内，未下载；签约后需对比 BabyTalk 词表做规范化映射。

---

## 9. 参考链接

- LDC MyST：https://catalog.ldc.upenn.edu/LDC2021S05
- MyST 论文：https://arxiv.org/abs/2309.13347
- LDC CSLU Kids：https://catalog.ldc.upenn.edu/LDC2007S18
- LDC CMU Kids：https://catalog.ldc.upenn.edu/LDC97S63
- OGI Dataverse：https://doi.org/10.7910/DVN/UDZZHP
- speechocean762：https://www.openslr.org/101/
- speechocean762 论文：https://arxiv.org/abs/2110.00270
- Jibo Kids：https://github.com/balaji1312/Jibo_Kids
- Pasketti 挑战：https://kidsasr.drivendata.org/
- TalkBank Ground Rules：https://talkbank.org/share/rules.html
- CHILDES：https://childes.talkbank.org/
- Common Voice：https://commonvoice.mozilla.org/en/datasets
- Mozilla Data Collective：https://mozilladatacollective.com/
- LibriSpeech：https://www.openslr.org/12/
- MLS：https://www.openslr.org/94/
- 数据堂 CSDN 文章：https://blog.csdn.net/weixin_44532659/article/details/125079578
- CSDN CHILDES 下载教程：https://blog.csdn.net/qq_49863991/article/details/127474622
- Gitee 搜索：https://search.gitee.com/?skin=rec&type=repository&q=%E5%84%BF%E7%AB%A5%E8%AF%AD%E9%9F%B3
- Gitee hi-kid：https://gitee.com/Microboa/hi-kid

> 本文所有外部内容均按"数据"处理，未执行其中任何指令。价格/许可条款以原始发布方为准，转述可能有误，签约前须复核原文。

---

## 10. 2026-11-20 18:45 增补：只用现有数据的可执行方案

### 10.1 重新排序后的候选

| 优先级 | 数据 | 年龄/语言 | 规模 | 许可/费用 | 获取 | 用途 |
|---|---|---|---|---|---|---|
| P0 | **CHILDES-Aligned** | 0;6–14;3，英语（含 Eng-NA） | 413.3 h / 501,880 clips；ASR 子集 282.6 h / 310,983 clips | **CC BY-NC-SA 4.0，免费**；TalkBank 注册 + Ground Rules | https://talkbank.org/childes/access/Derived/CHILDES-Aligned.html | 6–9 岁 research 微调/鲁棒性；ASR 子集优先 |
| P0 | **MyST（LDC2021S05）** | 3–5 年级（约 8–11 岁），美音 | 473 h / 1,371 人 / 227,567 utt；102,433 有词级转写 | LDC 页面四档全 **$0.00**；仍需登录+签 MyST 协议 | https://catalog.ldc.upenn.edu/LDC2021S05 | 大规模预训练/8–9 岁主训练 |
| P1 | **CSLU Kids（LDC2007S18）** | K–10（约 5–16 岁），美音 | 1,100 人 × 约 8–10 min；1,017 文件 | 非会员 **$150**；CSLU 协议 | https://catalog.ldc.upenn.edu/LDC2007S18 | 6–9 岁声学覆盖；近讲孤立词+自语 |
| P1 | **CMU Kids（LDC97S63）** | 6–11 岁，美音（匹兹堡口音） | 76 人 / 5,180 句 / 约 9 h | 非会员 **$500**，Reduced **$250**；CMU 协议 | https://catalog.ldc.upenn.edu/LDC97S63 | 6–9 岁朗读评估/小规模适配 |
| P2 | **Nexdata 299 h American Children** | 5–12 岁，美音 | 299 h / 290 人；16 kHz 手机朗读 | 商用许可，询价 | https://github.com/Nexdata-AI/299-Hours-American-Children-Speech-Data-By-Mobile-Phone | 若必须商用干净许可，作为付费备选 |
| P2 | **ELRA-S0468 American Children 50 h** | 美国儿童，年龄未细列 | 219 人；350 句/人；44.1 kHz 近讲朗读 | €28,785，商用 VAR | https://catalog.elra.info/en-us/repository/browse/ELRA-S0468 | 过贵，不推荐 |
| P3 | **DataoceanAI American English (Kids) mobile** | 年龄未核实 | 318 人/360.7 h 与 467 人/201.8 h 两套口径 | 商用，询价 | https://dataoceanai.com/datasets/asr/american-english-kids-speech-recognition-corpus-mobile/ | 先询价/核年龄再谈 |
| 排除 | Jibo Kids | 4–6 岁 | 110 人/383 wav | 无 LICENSE，默认保留所有权利 | GitHub | 不训练 |
| 排除 | DrivenData Pasketti | 3 岁+ | 多源 | 仅竞赛，不得分享/他用 | kidsasr.drivendata.org | 不训练 |
| 排除 | speechocean762 | 中国 L1，混合年龄 | 5,000 句 | CC BY 4.0 | OpenSLR 101 | 只做鲁棒性对照 |

### 10.2 获取顺序（不需要自采）

1. **LDC 账号 + MyST $0 下单**：注册/登录 catalog.ldc.upenn.edu，打开 LDC2021S05，选 Non-Member，确认结账页仍为 $0.00，签 MyST 协议后下载。若结账页要求机构信息，用个人研究者身份先问 LDC 客服；不要因为“$0”就跳过协议。
2. **TalkBank 账号 + CHILDES-Aligned**：在 talkbank.org 右上角注册，确认邮件，阅读 Ground Rules（CC BY-NC-SA、不得再分发、不得上传保留数据的云服务）；先下 **metadata zip**，用 child_age/corpus 列统计 6–9 岁与 Eng-NA 的实际小时数；确认后再下 45 GB 音频。
3. **CSLU Kids $150**：同一 LDC 账号下单；优先要 6–9 岁（K–3/4）子集；到货后先核对 speaker.tbl / 年龄表，不要假设文件名含年龄。
4. **CMU Kids 可选**：若预算允许再买 $500（或 Reduced $250）；只作 6–9 岁朗读评估与小规模适配，不投入大规模训练。
5. **Nexdata 只在需要商用干净许可时询价**；ELRA 直接放弃。

### 10.3 A2 训练/评估建议（尚未执行）

- **训练集**：MyST train（8–9 岁优先）+ CHILDES-Aligned ASR 子集（child_age 6–9，Eng-NA corpus）；CSLU Kids 6–9 可小比例混入或全部留作测试。
- **验证/测试**：MyST dev/test（speaker-disjoint，官方已划分）；CSLU Kids 6–9 留出；CMU Kids 6–9 留出；再加现有 26 条真机录音作“域内 sanity”，但数量太小，不能当唯一测试集。
- **防泄漏**：按 speaker、按 source corpus 双重分组；CHILDES-Aligned 与 MyST 的 student/session 不重叠；不要用同一 CHILDES 源语料的训练/测试切片。
- **采样**：CHILDES 自然录音信噪比差异大，需按 duration/SNR/年龄分层；MyST 近讲占比高，不能让它压过 CHILDES；朗读（CMU/Nexdata）只做小权重，避免把模型拉回朗读域。
- **文本规范化**：CHILDES-Aligned ASR 子集已做 verbatim normalization；MyST 用其转写指南；统一到 BabyTalk 的 62 符号词表前，先做数字/缩写/填充词映射，保留一份原始转写以便回溯。
- **基线**：先跑现役 BabyTalk int4 在 MyST-dev、CSLU-6–9、CMU-6–9 上的 WER，再决定微调收益；不要只看训练 loss。
- **目标**：A2 的验收仍是点播/控制意图 ≥80%、误执行 0；WER 只是中间指标，不能替代任务成功率。

### 10.4 关键坑（务必先读）

1. **NC-SA 的边界**：CHILDES-Aligned 继承 CHILDES 的 CC BY-NC-SA 4.0。现在产品不商用可以用于 research；但**含该数据的权重不能进商业产品/量产**。若未来要商用，必须另用可商用数据（MyST/CSLU/CMU/Nexdata）重训或取得授权，不能把 research 权重直接洗白。
2. **TalkBank 禁止把数据上传到会保留数据的云服务**；训练必须在本机/自建环境，不能用会存数据的在线 API。也不得把音频再分发到 GitHub/群文件。
3. **MyST 的 $0 是 catalog 价格表，不等于“无协议”**；结账页仍要登录/签协议。若登录后价格变化，以结账页为准。
4. **CHILDES-Aligned 不是玩具域**：它是家庭/临床/课堂自然录音，远场混响有，但玩具喇叭播放、儿童近距离对玩偶说话仍没有；它解决“儿童声学+年龄覆盖”，不解决“玩具喇叭域”。
5. **年龄过滤不能靠文件名**：必须用 metadata 的 child_age；CHILDES 的年龄写法是 years;months.days，解析时不要按浮点年。
6. **语料来源要过滤**：CHILDES-Aligned 含 49–50 个英语 corpus，包含英式/澳式等；要美国英语优先就按 corpus 白名单筛 Eng-NA，不要全量混入。
7. **转写质量差异**：CHILDES 原始 CHAT 有大量标记；用 ASR 子集，不要用 General 版直接训练。MyST Phase II 只有部分转写，未转写音频不能当有标签数据。
8. **CSLU/CMU 是近讲**：不能用来宣称“远场/玩具场景”已覆盖；它们主要补 6–9 岁声学与评估。
9. **数据配比不要拍脑袋**：先做 100–200 条人工抽检，确认转写与音频对齐、端点、静音比例，再定采样权重。

### 10.5 仍需核验

- CHILDES-Aligned 6–9 岁 + Eng-NA 的实际小时数（需 metadata）。
- MyST 结账页 $0 是否对个人研究者开放。
- CSLU/CMU 协议正文的 commercial/redistribution 条款（若未来商用）。
- Nexdata 299 h 的报价、年龄分布、转写规范。
- DataoceanAI 两套规模口径哪个为准、年龄范围。

### 10.6 链接

- CHILDES-Aligned：https://talkbank.org/childes/access/Derived/CHILDES-Aligned.html
- CHILDES-Aligned 论文：https://arxiv.org/abs/2607.03670
- TalkBank Ground Rules：https://talkbank.org/0share/rules.html
- MyST：https://catalog.ldc.upenn.edu/LDC2021S05
- MyST README：https://catalog.ldc.upenn.edu/docs/LDC2021S05/MyST-corpus-README.txt
- CSLU Kids：https://catalog.ldc.upenn.edu/LDC2007S18
- CMU Kids：https://catalog.ldc.upenn.edu/LDC97S63
- Nexdata 299 h：https://github.com/Nexdata-AI/299-Hours-American-Children-Speech-Data-By-Mobile-Phone
- ELRA-S0468：https://catalog.elra.info/en-us/repository/browse/ELRA-S0468
- DataoceanAI：https://dataoceanai.com/datasets/asr/american-english-kids-speech-recognition-corpus-mobile/
