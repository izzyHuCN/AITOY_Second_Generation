# 093 G · 生活与情绪问答 · 报告

状态：**ready（待总控/复核验收）**。只在本单工作区 `093/G/` 内写入；未操作硬件、串口、TF、录音、外放、网络、云或付费资源；未改动 092 及他单文件。

## 1. 依赖与输入核验

| 文件 | 核验 |
|---|---|
| `092/content/combined.csv` | 可读，7000 行；SHA256 = `1d7e0085039431d082d477d68aa0b524605e4354b9cc5f72306ba1b44961b206`，与共用约定一致 |
| `092/voice/index.csv` | 可读；SHA256 = `fbbbc2bfd8f70ba5102ead73b7885503a62c426c7ade9103affe991f4bc3ea6b`，与共用约定一致 |
| `092/word_coverage.csv` | 已读；作为高频词/根词与场景取舍参考 |
| `092/content/自审.md`、`092/验收.md`、`093/派发/共用约定.md`、`093/派发/G-生活与情绪问答.md`、`093/派发/receipt.py` | 已读 |

092 生活与情绪域 4213 条、498 个场景、181 个根词；旧库问题词数 2～11、回答 3～13。本单只在 `093/G/` 新建目录与文件。

## 2. 做法（先词与场景覆盖，再写问答）

1. 先读 092 生活与情绪 4213 条的根词/场景分布（play 185、home 173、talk 133、family 122、school 115、friend 98、eat 73、feel 58、help 34、worry 39、miss 33、care 29 等）及重点场景旧问答，确定旧库已覆盖的规则、定义、技巧类条目，缺口放在具体生活片刻里的自然话轮与当下应对。
2. **先写覆盖计划** `export/coverage.csv`（26 个场景、计划合计 650 条、优先层级、优先需求、根词计划与旧场景对照），之后才开始写问答。
3. 按 13 批、每批 50 条保存草稿（`work/drafts/batch01..13.txt`，4 列：需求|问题|回答|原始根词），由 `export/build_g.py` 生成 `export/batches/batch01..13.csv` 与 `export/input.csv`；每批与覆盖计划场景边界一致，规范化去重。
4. `root`：按场景需要与问题内容从 092 生活根词词表（181 个根词）中选用常用根词，共 54 个（如 game、friend、trip、mad、home、shared、help、hope、care、ask、wait、sleep 等；与 `roots_coverage.csv` 对应）。
5. `keyword`：取该问题中词频最低的普通词形（不含所有格/缩写撇号，必在问题中出现；使用 092 全库问题词频决定）。
6. 每批 50 条统一编号 `L0930001`～`L0930650`；`domain` 全部为 `生活与情绪`；`intent` 写成“场景 / 具体需求”（650 条唯一）；`scene` 26 个（≥25），覆盖任务指定的全部优先方向：打招呼、接话、想一起玩、家庭、手足、上学、用餐、出门、邀请与婉拒、分享与轮流、冲突与修复、孤单想念、紧张害怕、失望落空、情绪平复、求助安全、做客待客、睡前早晨、家务收拾、穿衣物品、买东西等候、身体不舒服、乘车、户外变天、运动输赢、初到新环境。
7. 自审近义：见第 4 节。被近邻检查标出或人工判断可互换的草稿行直接替换为新情境，替换过程记入 `export/rejected.csv`（60 行记录，含原因、最近邻与替换后题号）。

## 3. 交付物（均在 `093/G/`）

| 路径 | 内容 |
|---|---|
| `export/input.csv` | 650 条终表，UTF-8（无 BOM），八列顺序 `id,question,answer,intent,domain,scene,root,keyword`；ID `L0930001`～`L0930650` |
| `export/batches/batch01..13.csv` | 13 个分段文件，每批 50 条，与 input.csv 逐行一致 |
| `export/coverage.csv` | 26 场景词与场景覆盖表（计划数=实收数、实际根词及计数、关键词种数、旧库相近场景对照、缺口说明） |
| `export/roots_coverage.csv` | 54 个根词：本单条数/场景、092 生活域同根词行数、092 全库问题含该词形的题数 |
| `export/rejected.csv` | 60 条草稿剔除/替换记录（R093001～R093060）：原问、原答、原因、最近邻、替换题与映射 |
| `export/near_diff_pairs.csv` | **近邻差异表**：超过复核线的 63 对（vs 092 41 对、vs 本单内部 22 对），含相似维度与分数、双方问答、人工差异说明与保留结论 |
| `export/near_review_all.csv` | 650 条每条 vs 092 与 vs 新增 top-1 近邻（id、问题、分数、维度） |
| `export/near_old_top.csv`、`near_new_top.csv` | 全量近邻原始 top-1 表（供 F 复核） |
| `export/build_g.py` | 由草稿生成批次与总表，运行时校验句长/唯一性/关键词/根词 |
| `export/near_check.py` | 近邻检查（纯 numpy/scipy TF-IDF） |
| `export/finalize_g.py` | 生成/更新 coverage、roots_coverage、rejected、near_diff_pairs、near_review_all |
| `export/verify_g.py` | 独立只读核验 42 项，并写 `export/validation.json` |
| `export/validation.json` | 校验摘要（输入摘要、分布、检查计数） |
| `REPORT.md`、`DONE.json` | 本报告与回执（先写 REPORT.md，最后由 receipt.py 生成 DONE.json） |

## 4. 实测与自查结果

### 4.1 格式与分布（`verify_g.py` 实测，42/42 checks 0 failed）

- 行数 **650**；批次文件 **13 × 50** 与 input.csv 完全一致；ID 连续 `L0930001`～`L0930650`。
- 规范化（去撇号标点小写）`question`、`answer`、`intent` 各 650 唯一；`domain` 全部 `生活与情绪`；八列顺序完全一致。
- 场景 **26**（各 24～26 条，与覆盖表逐场景一致）；根词 **54**，均为小写单英文词；`keyword` 650/650 在问题中出现。
- 问题词数分布：3 词 4、4 词 26、5 词 91、6 词 160、7 词 192、8 词 108、9 词 48、10 词 20、11 词 1；**2～8 词 581 条（89.4%）**，9～11 词 69 条，均 ≤11（无 1～2 词行；要求为“优先 2～8、最多 11”）。
- 回答词数分布：6 词 2、7 词 10、8 词 72、9 词 209、10 词 208、11 词 116、12 词 30、13 词 3；**5～12 词 647 条（99.5%）**，13 词 3 条，均 ≤14。
- 回答无一处以反问句结尾（0 条），无 “internet/google/online/gps/secret/i can see/remember your family” 等越界承诺措辞；未让玩偶自称能联网、看见、定位或记住家庭隐私。
- 输入摘要：`export/input.csv` SHA256 = `1098af1bc919d2e328ea72564cb960ff48a91040f2df6d10c97d7516e2a3f12c`，116061 字节；coverage.csv SHA256 见 validation.json。

### 4.2 与 092 及本单内部的近义对照

- 本机无 torch / sentence_transformers，且默认 Python 3.13 的 sklearn 因 joblib 损坏无法导入；**未联网、未安装/升级任何包**。改用纯 numpy/scipy 自实现 TF-IDF（word 1-2gram 与 char 3-5gram 取较大余弦），对 092 全库 7000 题与本单 650 题逐条比较问题(q)、回答(a)、问答组合(joint)三类相似度；对答案相似度按旧流程减 0.055 后取最大作为复核分，记录每条的 top-1 近邻。
- 最高复核分：vs 092 **0.7128**（L0930341 回答与 E0900170 都含 “tell a trusted adult what happened”，问题分别是考试作弊同伴压力与被批评前担心，非可互换）；本单内部最高 **0.6124**（L0930009 怎么接电话 vs L0930198 害怕接电话，需求不同）。
- 复核线以上：vs 092 ≥0.55 有 41 条、≥0.50 有 85 条；内部 ≥0.50 去重后 22 对。逐对人工看后**均保留**，差异写入 `export/near_diff_pairs.csv`（63 对，含 41 对旧库 + 22 对内部；无缺注）。
- 被判定重复/过近/句架重复的草稿行已替换：共 **60 条**，见 `rejected.csv`。典型：完全重复（I'm too excited to sleep. / My zipper is stuck.）、近重复（My tower fell down again. / I lost my library book. / My desk is a mess. 等）、回答过近（如饭盒/水瓶打不开、失物招领套式）、句架重复（4 条 I'm nervous about... 已改写）。
- 抽取 18 条人工目检了英文自然度与年龄语气（非全量逐条听审/审核）。

### 4.3 未做 / 限制 / 留待复核

- **未用 092 的 MiniLM 嵌入复核**（缺 torch/sentence_transformers，且 sklearn 导入失败），本次是词法/字符 TF-IDF 近邻而非语义模型；阈值 0.72 的直接语义分数未测。**未做**发音前端 gen_tts_ids、TTS 合成、音频审听、真人/听感验收。
- **未做**逐条科学事实审查（本单刻意避开具体科学知识与节日，主题为生活场景与情绪应对）；未做成人/儿童实读。
- 部分回答以 “Ask a grown-up / Tell a grown-up” 开头（这是 6～9 岁场景的自然求助表达），每句均带具体后续动作/情境，无完全相同答案（650 个回答规范化唯一）。
- 根词是参考 092 根词词表按场景/触发词归类的常用词标签（54 个）；个别标签（如 acting silly 归入 sad）较粗，供 F 归并时复核。
- 所有 650 条为**待审候选**，未合入共享主表，未生成音频，未写卡，未做任何硬件/上板/云操作。
- 下一步：由 F 用其语义检查器与人工规则复核格式、意图独立性、年龄语气并合并；如需 MiniLM 版近邻分数，可在有 torch 的环境重跑对比后更新本单结果。

## 5. 复核命令（从任意目录可执行，脚本用 `__file__` 定位）

PowerShell（解释器 `C:\Miniconda\python.exe`，Python 3.13.9，含 numpy/scipy）：

```powershell
& 'C:\Miniconda\python.exe' -B 'C:\AITOY_NEW\Second_Generation\transition-20261208\en-asr-target\specialized-asr\core-rebuild\真人定向采集\093\G\export\verify_g.py'
& 'C:\Miniconda\python.exe' -B 'C:\AITOY_NEW\Second_Generation\transition-20261208\en-asr-target\specialized-asr\core-rebuild\真人定向采集\093\G\export\build_g.py'
& 'C:\Miniconda\python.exe' -B 'C:\AITOY_NEW\Second_Generation\transition-20261208\en-asr-target\specialized-asr\core-rebuild\真人定向采集\093\G\export\near_check.py'
& 'C:\Miniconda\python.exe' -B 'C:\AITOY_NEW\Second_Generation\transition-20261208\en-asr-target\specialized-asr\core-rebuild\真人定向采集\093\G\export\finalize_g.py'
& 'C:\Miniconda\python.exe' -B 'C:\AITOY_NEW\Second_Generation\transition-20261208\en-asr-target\specialized-asr\core-rebuild\真人定向采集\093\派发\receipt.py' G ready
& 'C:\Miniconda\python.exe' -B 'C:\AITOY_NEW\Second_Generation\transition-20261208\en-asr-target\specialized-asr\core-rebuild\真人定向采集\093\派发\receipt.py' check
```

注意：`build_g.py` 会重写 `export/batches/*.csv`、`input.csv`；`finalize_g.py` 会重写覆盖/近邻差异等表；`receipt.py G ready` 冻结 REPORT.md 与 export/ready/merged 的 `DONE.json`（已 ready 后 receipt 会拒绝再改；需要修订请先复核说明内另行处理）。

## 6. 资源与协作

- 只用本机 CPU（Python + numpy/scipy），无 GPU、无网络、无外部 API/云、无硬件、无麦克风/串口/烧录。
- 读取：092 上述文件、093/派发 文档与回执脚本、根目录 README/HANDOVER/STATUS/AGENTS/PRODUCT_CONSTRAINTS、093 任务单（只查接口）。
- 写入：仅 `093/G/` 下 export、work 与根 REPORT.md/DONE.json。未改 092，未改相邻 A/B/I 目录，未重派或转发他人任务。
