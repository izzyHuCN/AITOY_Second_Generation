# 093 E · 公开真人短句采集与隔离交付报告

状态：E 单完成，仅写 `093/E/`。训练候选在 `E/export/`；本机盲留在 `E/holdout/`（不入 export，也不在 receipt.py 哈希范围内）。所有条目均为公开发布真人整段录音的 `2～5` 个英文词的独立原句，只做原片来源保留、格式转换和重采样（LibriTTS-R：24 kHz WAV → 16 kHz 单声道 16-bit PCM；VCTK：原有 48 kHz 转换结果复用），未切词、拼接或 TTS 合成；未逐条听审。

## 1. 数量结论

| 分组 | 条数 | 说话人编号 | 分钟 | 独立规范文本 | 最大单人条数 |
|---|---:|---:|---:|---:|---:|
| 导出训练集（export，role=train） | 1404 | 175 | 31.54 | 1404 | 111 |
| 本机盲留（holdout，role=blind） | 214 | 24 | 4.98 | 214 | 33 |
| 合计（筛选后待分组） | 1618 | 199 | 36.52 | 1618 | — |

`1000 条 / 100 个编号` 的数量与编号目标已达成；**目标词覆盖存在大量缺口**（见第 3 节），不能把数量达标当作词覆盖或儿童体验达标。盲留 214 条/24 编号全部来自相对 091 old+new、历史 people 集合和 092 manifest 说话人均未见的新说话人，说话人与导出的 175 个编号完全不相交。

导出按来源：

| 来源 | 条数 | 编号 | 分钟 |
|---|---:|---:|---:|
| LibriTTS-R | 1386 | 162 | 30.70 |
| VCTK | 18 | 13 | 0.84 |
| 合计 | 1404 | 175 | 31.54 |

导出按词数：2 词 228、3 词 326、4 词 384、5 词 466。按文本标签（可多选）：negative 184、daily_emotion 46、rare 5；标签是词表/规则命中估计，不等于语义或真实情绪。

## 2. 新增编号、历史复用与独立文本

说明：`unseen091` 依 `091/asr/old.csv + new.csv` 的说话人集合；`new_id` 依 091 早期历史集合（`common.get_locks` 的 people）；两者口径不同，均保留在 manifest。

| 口径（导出训练集 1404 条） | 条数 | 说话人编号 | 分钟 |
|---|---:|---:|---:|
| `unseen091=1`（091 old+new 未见编号） | 616 | 103 | 13.68 |
| `unseen091=0`（复用 091 训练编号） | 788 | 72 | 17.86 |
| `new_id=1`（相对 091 早期历史集合为新编号） | 125 | 27 | 2.76 |
| `new_id=0`（相对该口径为历史编号） | 1279 | 148 | 28.78 |
| 不在 092 manifest 说话人集合 | 部分 | 80 | — |
| 在 092 manifest 说话人集合（允许复用编号，但原片/PCM/文本均不同） | 部分 | 95 | — |

规范文本（小写仅保留 a–z）1404 条互不重复，且与 091 训练原片、091 评测、090 pairs、092 manifest 及 7000 题（另含 091/content/combined.csv 若存在）规范文本零重合；原片 SHA-256、PCM SHA-256 也逐项零重合（见核验）。

## 3. 目标词缺口（详见 export/word_gap.csv）

词形命中（按空格分词，缩略词不拆词）；`miss` 已排除称呼语 `"Dinner at seven, Miss."`，只保留动词/词形候选。

| 词/主题 | 训练条数 | 训练编号 | 盲留条数 | 状态/说明 |
|---|---:|---:|---:|---|
| happy | 2 | 2 | 0 | 少量覆盖，不足 |
| mad | 1 | 1 | 0 | 少量覆盖，不足 |
| sad | 0 | 0 | 0 | **缺口（0）** |
| miss | 1 | 1 | 0 | 仅 "He didn't miss your fault." 词形候选，语义/自然度需复核；称呼语已剔除 |
| hungry | 2 | 2 | 0 | 少量覆盖，不足 |
| not | 80 | 62 | 9（7 编号） | 数量较多，但语义未听审 |
| game | 0 | 0 | 0 | **缺口（0）** |
| toy | 0 | 0 | 0 | **缺口（0）** |
| paper | 1 | 1 | 0 | 少量覆盖，不足 |
| class | 1 | 1 | 0 | 少量覆盖，不足 |
| food | 1 | 1 | 0 | 少量覆盖，不足 |

其他否定/改口常见词：no 44 条/36 编号、never 7/7、don't 13/12、didn't 4/4、can't 5/4、won't 2/2、nothing 14/10、without 3/3；instead/actually 为 0，wait 4/3，i mean 2/2。更多词（angry、tired、afraid、glad、sorry、school、play、friend 等）在 word_gap.csv 逐词列出。**未覆盖词不得用合成音、单词片段或剪长句补足；缺口如实保留。**

## 4. 方法、隔离与筛选口径

- 先扫本机公开来源与历史锁集，再抓取公开外部来源。历史锁集（`locks_summary.json`）：禁用说话人 3511、PCM 79246、原片 SHA 78836、规范文本 71720；另按 091/092/090/068/069/072/079/083–087 的评测与 hold/dev 说话人哈希和编号做隔离。090 四份 pairs 文件含 770 个评测 PCM、385 条规范 ref、309 个说话人哈希；091 eval 的 PCM/ref 亦纳入排除。固定输入 `092/content/combined.csv` SHA-256 为 `1d7e0085039431d082d477d68aa0b524605e4354b9cc5f72306ba1b44961b206`，`092/voice/index.csv` 为 `fbbbc2bfd8f70ba5102ead73b7885503a62c426c7ade9103affe991f4bc3ea6b`；SentencePiece 词表固定 `d9b04033136c5d0413047fe94d2f0ab6cb088d292014bb076ee1700bdac545a9`，本构建对全部 1618 条复核 token 解码与文本一致。
- 本机扫描：085 的 6225 条 inventory 全部命中历史 held SHA（qc_local 中通过音频初检的 1960 条均因此剔除，写入 excluded.csv）；091/asr/audio 本地 1555 个未登记孤儿按 E 文本规则 0 条通过（全 pool 16006 孤儿中 1411 条通过，但本地无对应音频）；039/gpu 本地 manifest 13070 行经锁过滤与 E 文本规则 0 条通过。092 已有原片（092/short/audio 中 092_extra 候选）本地初检通过 533 条，再按最终文本表剔 60 条 bad2（092 final.py 的人工排除表），得 473 条进入最终分组。
- 新增外部数据：ModelScope 镜像 `pengzhendong/libritts_r` 固定 revision `5cedeb3738fc506db87e2eadcd31c4a99d66cdcb`，使用 092 未用过的 11 个分片（split1 train.clean.360 的 13/20/57；split2 train.other.500 的 8/17/45/48/49/57/58/70）。先由 092 pool1/pool2 全量元数据（136 个未用分片、10,980 条 E 文本规则通过、982 编号）规划选片，再顺序下载并逐片校验 Size/SHA-256。11 片实际 Parquet 行中按计划命中 1176 条，逐行核对 id、text_normalized、text_original、speaker_id 与 audio 解码；QC 后接受 1146 条（新增说话人 101，全部不在 092 manifest 说话人集合；其中 635 条 unseen091=1、316 条 new_id=1），剔除 30 条（intra_dup 22、held_or_used_text 7、edge 1）；再剔除 vocative_miss 1 条（`"Dinner at seven, Miss."`），得 1145 条进入最终分组。未下载 SLR83/SLR70/VCTK 新音频。
- 音频初检沿用 092/本地 `qc_local.py` 口径：时长 0.48–5.5 秒、长度 >320 samples、语速 3–23 字符/秒、RMS ≥0.003、峰值 <0.999、帧活跃比例 ≥0.35、首尾边界比 ≤0.6、CTC token 长度/重复约束，并复核原片 SHA 与 PCM SHA。全部在 CPU 离线执行，未运行训练或设备测试。
- 切分在候选去重/过滤后、最终导出前按说话人先切：仅从 `unseen091=1 且 new_id=1 且不在 092 manifest 说话人` 的 35 个可用编号中，按 `sha256("E093blind|"+speaker)` 十六进制升序选入，直到盲留达到约 12% 条数与 12% 编号（实际 24 个编号、214 条）。同一说话人不跨 export/holdout；盲留 214 条全部满足 unseen091=1、new_id=1、not92。导出 role=train、盲留 role=blind。盲留仅存于 `E/holdout/{manifest.csv,short.pcm,audio/}`，不进入 export。
- 文本规则沿用 092 `select92/final/bad.txt` 与 `rules92.py` 的句子格式、词典、排除词、人工 bad2/unsafe；修复了此前 `rules92.py` 对 `final.py` 中 `split('|')` 的 AST 解析遗漏（旧解析把 bad2 拆成单词集合而失效），本轮按真正 82 条 bad2 复核旧 533 条，剔 60 条；新候选 1146 条无新增 bad2 命中，另剔 1 条 vocative Miss。全部规范文本、原片 SHA、PCM SHA 在导出和盲留间及与历史/091/092/评测/7000 题之间零重合。

## 5. 来源、许可与字节账

- 采用来源许可：[LibriTTS-R 官方说明](https://www.openslr.org/141/)（Koizumi、Zen、Karita 等，2023，CC BY 4.0）；[ModelScope 镜像](https://www.modelscope.cn/datasets/pengzhendong/libritts_r) 固定 revision `5cedeb3738fc506db87e2eadcd31c4a99d66cdcb`。**透明说明**：ModelScope API 的 License 字段写 "Apache License 2.0"，与该仓库 README 和 OpenSLR 上游 "CC BY 4.0" 不一致；本轮按上游 CC BY 4.0 保留署名、作者、许可、样本编号及修改记录（24k→16k 重采样；不改变文本），未单独核查具体出版物/各地区第三方权利，对外分发前需复核署名与变更说明。
- 092 已有 LibriTTS-R 13 个分片（`lib_1_18/34/52/7`、`lib_2_11/21/24/32/33/4/52/89/93`）与 VCTK 0.92 原片为**本地复用**，本轮新增下载 0 字节；其来源 URL、固定版本（092 LibriTTS-R `0d1718db351207d5a493135a62d5ed8cc4733830`；VCTK DOI 10.7488/ds/2645）和许可列在 `export/sources.csv`。VCTK：[University of Edinburgh VCTK 0.92](https://datashare.ed.ac.uk/handle/10283/3443)，Yamagishi、Veaux、MacDonald，2019，CC BY 4.0。
- 新增网络账：11 个 Parquet 分片共 **5,948,866,414 字节**（逐片记录 URL/版本/分片路径/大小/SHA-256 于 sources.csv 与 summaries/libsrc_downloads.jsonl）；`E/work/meta/` 落盘元数据快照 4,607,708 字节 + `openslr_resources.html` 33,857 字节 = 4,641,565 字节；**落盘可核算新增网络数据合计 5,953,507,979 字节 < 6 GiB（6,442,450,944 字节）**，余量 488,942,965 字节。未落盘的少量远程探针/查询响应未逐字节计量（不宣称精确总传输量）；按已记录账未超预算。旧 092/VCTK 本地复用不计入 E 新增网络账。
- 未采用来源：SLR83 元数据文本初筛 770 条/120 说话人（happy 多为节日问候、miss 多为称谓），SLR70 元数据初筛 232 条/24 说话人，均未下载音频且授权未进一步核查，不纳入；VCTK datashare 新 Range 单路实测约 6.5–23 KB/s，069 本地缓存无对应新 ID，未下载新音频（文本候选 1743 条）；其余未用 LibriTTS-R 分片 E 文本初筛通过 10,980 条/136 片/982 编号，本轮预算内只下载 11 片，其余未取音频、不纳入。仅用于元数据的来源标为 not_verified_not_adopted，不冒称已排除授权风险或已抓取。
- 来源与排除明细见 `export/sources.csv`、`export/excluded.csv`（2062 行：新分片 QC 30、post_filter 61、085 锁定 1960、QC 失败聚合 5、未取回/扫描摘要 6）。

## 6. 文件、复现与核验

核心交付（均在 `E/export/`）：

| 文件 | 大小 | 说明 |
|---|---:|---|
| manifest.csv | 448,824 B | 1404 行训练清单，字段顺序与 092 一致；path 相对 audio；role=train；offset 为 short.pcm 字节偏移；rank 0..1403 |
| short.pcm | 60,559,918 B | 16 kHz 单声道 signed 16-bit LE，逐条 SHA 对应 pcm 列 |
| word_gap.csv | 6,534 B | 目标词/否定/改口/生活/情绪逐词统计与缺口说明 |
| sources.csv | 18,244 B | 分片 URL、版本、大小、SHA、许可、统计与未采用来源 |
| excluded.csv | 522,408 B | 排除明细与聚合说明 |
| verify.py | 9,325 B | 纯标准库离线核验；读 export + holdout + 只读基线 |
| code/、summaries/ | — | 本轮核心脚本与摘要归档（含抓取、处理、构建、锁集摘要等） |

核心哈希：

- manifest.csv SHA-256：`e723fdabaec37a4fb1ca1250cf514d0168b1789fa0ffdc0bcfa40d87ca302143`
- short.pcm SHA-256：`a9edab9e00c7aad39f4f7977b5bc810a83b5302ceff29396ccb9c7ff85b52cb5`
- 本机盲留 `E/holdout/manifest.csv` SHA-256：`fd0abc656176b1472729798ee4f50b813102030b491058f1069cd871efd9a6a2`；`holdout/short.pcm` 9,569,280 B，SHA-256 `0749be112cbfbd78cf5f93f60354a460012a86f40ddc22dcce22e2eda1fe87a7`。holdout 不在 export/ready/merged，故不在 receipt.py 哈希表内，但 verify.py 会核验其字节和说话人隔离。

复查命令（工作目录 `C:\AITOY_NEW\Second_Generation`）：

```powershell
& '<USER_HOME>\AppData\Local\Programs\Python\Python312\python.exe' -B 'transition-20261208\en-asr-target\specialized-asr\core-rebuild\真人定向采集\093\E\export\verify.py'
cd 'transition-20261208\en-asr-target\specialized-asr\core-rebuild\真人定向采集'
& '<USER_HOME>\AppData\Local\Programs\Python\Python312\python.exe' -B '093\派发\receipt.py' E ready
& '<USER_HOME>\AppData\Local\Programs\Python\Python312\python.exe' -B '093\派发\receipt.py' check
```

提交前预跑 verify.py 结果：`PASS export 1404 items 175 speakers 60559918 pcm bytes 90573869 raw audio bytes`；`PASS holdout 214 items 24 speakers 9569280 pcm bytes`；`ALL CHECKS PASSED`。核验覆盖：逐条重算原片 SHA、PCM SHA、样本数、offset/rank 连续性与文件尾无余字节，重复检查，manifest 字段与文本/词数，规范文本与 091 old/new、091 eval、090 pairs、092 manifest、7000 题交叉零命中，090 说话人哈希与 dev/hold 说话人零命中，export 与 holdout 编号/原片/PCM/文本互斥，盲留 unseen091=1/new_id=1/不在 092。全部 1429 个 export 文件（1404 音频 + 6 根文件 + 13 code + 6 summaries）与 REPORT.md 共 1430 个文件由最后一步 `receipt.py E ready` 生成 `E/DONE.json` 冻结哈希；状态 ready 仅表示待验收，之后不再改 E/REPORT.md、E/export 或 E/ready/merged；核验回执使用只读 `receipt.py check`。

## 7. 未做项与风险限制

- 未逐条听审、未做人耳语义/情绪/儿童适宜性验收；没有硬件、串口、TF、烧录、录音/声卡、云资源、SSH、上传、训练或端侧识别实测。E 仅交付训练候选语料；LibriTTS-R 为成人公开朗读，文本含文学/历史语汇，可能存在上下文依赖、原转写错误、歧义或儿童不适宜内容（如个别暴力/成人主题词句），下游使用前需再做内容与声学复核；不要把词形命中当作语义一致，也不要把本语料直接当产品对话文本。
- 目标词覆盖不足：sad、game、toy 为 0；happy/mad/miss/hungry/paper/class/food 等仅 1–2 条，且 miss 仅 1 条语义略生硬的词形候选；未用合成音、剪长句或降标准补齐，缺口保留在 word_gap.csv。
- 说话人编号沿用数据源标注，未做跨库声纹/身份鉴定；不允许把说话人编号当作跨数据集身份确认。导出单人最多 111 条（`librispeech:5181`），建议训练时按说话人做采样权重或上限限制；盲留单人最多 33 条。
- 未落盘的小型网络探针响应未逐字节计量，新增网络账为落盘可核算值 5,953,507,979 B；许可差异与未采用外部来源说明见第 5 节，不作精确总流量或授权无风险声明。
