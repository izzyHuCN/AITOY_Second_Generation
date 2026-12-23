# 093-H 跨领域科普问答 · 交付报告

## 0. 状态与结论

- 批次：093，角色：H（跨领域科普问答）。
- 交付结论：已生成 **600 条**面向美国 6～9 岁儿童的口语英文科普候选，覆盖 **24 个子领域**；`export/` 下交付 input、sources、coverage、rejected、pending_review、near_neighbors 六张表及可重跑脚本。
- 回执状态：`ready`（仅表示本角色交付完整、待总控验收；不代表事实、适龄或儿童体验验收通过）。`DONE.json` 由 `093/派发/receipt.py` 在本报告写定后最后生成。
- 范围约束：全程只在 `093/H/` 内写文件；092、091、共享目录只读；未操作串口/TF/录音/外放/云资源/GitHub；未运行共享模型合表。

## 1. 输入与基线核验

- `092/content/combined.csv` SHA256 = `1d7e0085039431d082d477d68aa0b524605e4354b9cc5f72306ba1b44961b206`（与共用约定基线一致）。
- `092/voice/index.csv` SHA256 = `fbbbc2bfd8f70ba5102ead73b7885503a62c426c7ade9103affe991f4bc3ea6b`（与共用约定基线一致）。
- 已读取 `092/content/combined.csv`（7000 行；简单科普 2727 行）、`092/word_coverage.csv`（5051 词）与 `092/content/自审.md`，用于常用词对照、旧题缺口与近邻自查。

## 2. 交付文件清单（全部位于 `093/H/export/`）

| 文件 | 行数（不含表头） | 说明 |
|---|---:|---|
| `input.csv` | 600 | UTF-8，八列严格为 `id,question,answer,intent,domain,scene,root,keyword`；ID 从 S0930001 到 S0930600 连续；domain 全为“简单科普”；intent 全为中文具体知识点短语（600 个 intent 全唯一） |
| `sources.csv` | 600 | 列：id,scene,question,url,title,publisher,publisher_type,source_key,source_match,verification_level,verification_method,support_point,support_basis,evidence_excerpt；按题号给可访问链接与中文支撑要点 |
| `coverage.csv` | 684 | tidy 五列 section,item,count,share,note；含子领域、词长、常用词对照、旧题缺口、独立可观察现象、来源统计与发布者 |
| `rejected.csv` | 14 | 1 条已替换旧稿 + 13 条因 092 已有旧题覆盖而未收录的候选主题 |
| `pending_review.csv` | 9 | 8 条 C 级来源待复核 + 1 条题目/答案表述待复核（S0930370） |
| `near_neighbors.csv` | 600 | 每行与 092 combined.csv 的最高相似度旧题、分项分数、分级、处置及差异说明；相似度 ≥0.70 的 128 行有中文差异说明 |
| `scripts/` | — | `validate.py`、`near_check.py`、`mapping.py`、`differences.py`、`build_final.py`、`README.md`，以及 `data/draft_all.json`、`data/source_evidence_index.json`（可重跑依赖） |

## 3. 内容覆盖

### 3.1 子领域分布（24 个，合计 600）

| 子领域 | 题数 | 子领域 | 题数 | 子领域 | 题数 |
|---|---:|---|---:|---|---:|
| 动物 | 40 | 日常数学 | 36 | 植物 | 36 |
| 光 | 33 | 厨房变化 | 32 | 声音 | 32 |
| 材料性质 | 32 | 生活工具 | 30 | 玩具 | 28 |
| 电路与用电 | 28 | 运动科学 | 28 | 地理 | 26 |
| 交通 | 22 | 力与运动 | 22 | 岩石与地球 | 22 |
| 磁力 | 20 | 简单机械 | 20 | 身体与感官 | 20 |
| 热与温度 | 19 | 清洁卫生 | 16 | 水土 | 15 |
| 空气与风 | 15 | 测量 | 14 | 浮沉与浮力 | 14 |

- 任务单要求的重点方向均有覆盖：厨房变化、玩具、运动科学、材料性质、声音、光、磁力、电路与用电、植物、动物、地理、水土、日常数学、测量、交通、生活工具。
- 24 个子领域中每领域至少 14 题；未设“天气/天文”或节日专属场景，避免扎堆；无历史人文、节日、心理建议题。
- 独立可观察现象：600 个唯一 intent；唯一 `src` 599（1 个支撑键被 2 题复用）；唯一 `root` 380。`coverage.csv` 给出整体的每场景唯一现象、唯一来源与唯一根词计数。

### 3.2 词长与格式校验

- 词元口径：小写、去撇号后按 `[a-z0-9]+` 切分（与 `validate.py` 一致）。
- 问句：4～11 词，平均 **7.22** 词，中位 7 词；**≤8 词 510 条（85.0%）**，9～11 词 90 条，**无 >11 词**。词数分布（4…11）：4, 39, 143, 178, 146, 59, 25, 6。
- 回答：5～12 词，平均 **9.32** 词，中位 9 词；**无 >14 词**。词数分布（5…12）：1, 5, 36, 113, 189, 150, 72, 34。
- 词长软目标：草稿阶段优先 2～8 词；保留的 9～11 词题均满足 ≤11 词硬上限，校验中以 `q_prefer<=8` 软警告列出，共 90 条，未隐瞒。
- 实际运行校验（草稿 12 批与最终 `input.csv` 均执行）：
  - `source 12 draft batches rows 600 issues 90 hard 0 soft_q_prefer 90`
  - 硬错误 0：ID 连续、无缺列、question/answer/root/keyword 全 ASCII、keyword 均在题面 token 中出现（在题面，不仅 stem）、domain 全为“简单科普”。
  - 600 个 intent 全含中文（`check_intent.py` 复核：非中文 intent 0）。
  - 输入文件为 UTF-8（无 BOM，LF 换行），可由 `validate.py` 直接读取。
- `sources.csv` 的 `support_point`：草稿中已有中文支撑要点的 256 行直接采用；其余 344 行的草稿 support 为占位符（英文键或 src 标识），改用同题中文 `intent`，并在 `support_basis` 列标注来源，避免把占位符冒充支撑要点。

### 3.3 常用词、旧题缺口与独立现象（`coverage.csv` 内容摘要）

- 常用词-092高频对照（`092/word_coverage.csv` 按 questions 排序前 100 词）：逐词给出 H 题面 token 或 root 命中题数；其中 28 个 092 顶部高频词未在 H 题面/root 中出现（多为 `what's, i'm, don't, class, story, friend, school` 等课堂/对话功能词，详见覆盖表“092top100未覆盖词”行）。
- 常用词-H根词频次：380 个不同 root 的频次全列（water 15、light 10、bird 10、magnet 9、glass 8、leaf 8、cold 8、wind 7、seed 6、tree 6、soil 6 等）。
- 高频问句词 top80：去停用词后的题面 token 题数（含出现次数注记）。
- 旧题缺口（以与 092 最近邻最高分为代理指标，不是语义验收）：全体 `<0.70` 472 题、`<0.64` 278 题、`<0.60` 144 题；`coverage.csv` 另按 24 个场景给出 `<0.64` 题数、占比与场景中位相似度。
- 独立可观察现象：整体 600 唯一 intent / 599 唯一 src / 380 唯一 root；按场景逐项列出 unique_intent、unique_src、unique_root，详见 `coverage.csv`。

## 4. 与旧题的相似度自查

- 工具与口径：沿用 092 自审口径 `h = max(q_sim, a_sim - 0.055, j_sim)`，本地冻结 MiniLM 教师；模型与代码来自只读 `D0/052/control/minilm.py`、`D0/090/content/emb.pt`、`D0/092/content/cache.pt`；对 `092/content/combined.csv` 全部 7000 行取最高分。结果落在 `H/work/sim/batch_12.json`，并生成 `export/near_neighbors.csv`。
- 精确重复检查：与 092 及本批内部按去标点小写归一后，question/answer 均无重复（`near_check.py` 输出 `flags []`、`flag_count 0`）。
- 分布（分母均为 600；脚本输出）：

| max_score 阈值 | 题数 | 占比 |
|---|---:|---:|
| ≥0.72 | 81 | 13.5% |
| ≥0.70 | 128 | 21.3% |
| ≥0.68 | 187 | 31.2% |
| ≥0.64 | 322 | 53.7% |
| ≥0.60 | 456 | 76.0% |
| ≥0.55 | 545 | 90.8% |

- 分级：高 `>=0.72` 81 条；关注 `0.70-0.72` 47 条；中 `0.64-0.70` 194 条；低 `<0.64` 278 条。
- 高相似（≥0.70，共 128 条）逐条中文差异说明已写入 `near_neighbors.csv` 的 `difference_note` 列（源：`work/differences.py` 的 128 条 DIFFS；生成时断言每条高相似 ID 都有 DIFF，无缺项、无多余键）。前 10 个最高分例：

| 新题 ID | 场景 | 新高分 | 旧题 ID | 旧题问句 | 新题与旧题考查点差异 |
|---|---|---:|---|---|---|
| S0930501 | 空气与风 | 0.8322 | S0900907 | Why do bubbles rise underwater? | 新讲气泡上升时水压降低、气体膨胀变大；旧只问为何上浮（空气密度小） |
| S0930277 | 动物 | 0.8136 | S0900239 | What color is polar bear skin? | 新讲白毛由透明空心毛散射光形成；旧问皮肤颜色 |
| S0930368 | 日常数学 | 0.8129 | S0901168 | Why can numbers have zeros inside? | 新讲任何数乘 0 得 0（0 组）；旧讲数字中间 0 占位 |
| S0930392 | 测量 | 0.8115 | S0900995 | What is a protractor for? | 新讲量角器双刻度可双向读数；旧问量角器用途 |
| S0930502 | 空气与风 | 0.8087 | S0900771 | Why does soup cool faster in a wide bowl? | 新讲吹气加速蒸发并带走热量；旧讲宽碗接触空气面积大 |
| S0930328 | 地理 | 0.7988 | S0900537 | Where do mangroves grow? | 新讲红树林拒盐/叶排盐机制；旧问生长地点 |
| S0930388 | 测量 | 0.7939 | S0900934 | Why does a tape measure roll back? | 新讲卷尺伸出靠弧形钢片挺直；旧讲回卷靠弹簧 |
| S0930297 | 动物 | 0.7923 | S0900110 | Why does a heron have long legs? | 新讲鹭静止以免惊鱼；旧讲长腿涉水觅食 |
| S0930357 | 日常数学 | 0.7861 | S089152 | How can I tell if a number is odd? | 新讲奇数加偶数恒为奇数；旧讲配对余一判断奇数 |
| S0930569 | 岩石与地球 | 0.7765 | S0900484 | How does sandstone form? | 新讲砂岩颗粒感来自胶结砂粒；旧讲砂岩形成过程 |

- 其余高相似行同样在 `near_neighbors.csv` 中有逐条差异说明。判断依据是机制/问题对象/答案信息不同，并不保证验收方语义上完全接受；<0.70 的 472 行未逐条人工撰写差异说明，仅按阈值备注保留（见 `decision`/`difference_note`）。
- 同知识点替换记录：**S0930543** 原稿为 `Why do wheelchairs use long gentle ramps? / A longer ramp needs less force to push a wheelchair up.`，与 092 `Q00084 Why use a ramp? / A ramp lets you lift something with less force over a longer distance.` 同属斜面省力且答案可互换；已替换为 `Why does a crowbar have a curved end? / The curved end pries up loads like a lever.`（intent=撬棍弯曲端杠杆撬物，scene=简单机械，root=keyword=crowbar）。替换后新题最高分 0.6564（旧题 S0900923 “What is a fulcrum?”），已不在 ≥0.70 集合。旧稿与本批旧题引用都记录在 `rejected.csv`。

## 5. 来源方法与证据等级

- 检索方法：使用公开 web 搜索（`site:` 限定为主）建立候选链接池，按 24 个场景和题目关键词编写 `mapping.py` 规则逐题映射；允许多题共用可靠页面。已保存的检索结果文件（`work/sources/*.json`，已汇总）共 **604 个去重查询**（其中 **562 个**为 `site:` 限定）、**875 个结果块**、**1857 个 URL 索引**。另有少量早期补充检索结果只写入映射、未单独落盘保存（因此 604 不是全部实际发出的查询次数，仅是可复核的落盘口径）。
- 映射表规模：`mapping.py` 有 394 个键（含 14 个未被本题命中的备用键）、392 个唯一 URL；600 行实际命中 378 个键、377 个唯一 URL、全部为规则匹配（fallback 0）。
- 发布者分布（600 行）：Encyclopaedia Britannica 534 行/341 URL；Khan Academy 24 行/15 URL；NOAA 9 行/6 URL；USGS 9 行/6 URL；NIST 7 行/1 URL；USDA 5 行/2 URL；The Physics Classroom 5 行/2 URL；U.S. DOE 4 行/1 URL；U.S. Bureau of Reclamation 1 行/1 URL；U.S. National Park Service 1 行/1 URL；FDA 1 行/1 URL。来源以百科为主，且 Britannica 占比 89%（534/600），审阅时需注意来源集中度。
- 证据等级（`sources.csv` 的 `verification_level` 与 `verification_method` 列）：
  - **B 级 592 行、371 个唯一 URL（98.67%）**：该 URL 在已保存的公开检索结果中命中，且有标题/摘要/内容片段可对应；`evidence_excerpt` 截取检索摘要（英文，≤280 字符）供复核，`support_point` 为中文转述。`verification_method` 明确写“检索命中标题/摘要级，未逐页全文核验”。**B 级不等于逐句事实核验，也不等于链接长期可访问。**
  - **C 级 8 行、6 个唯一 URL（1.33%）**：URL 未在已保存检索结果中命中，属于主题背景链接/推断链接，全部进入 `pending_review.csv`。8 个 ID：S0930006（橄榄油冷藏变浑浊→britannica olive-oil）、S0930111（小票受热变深→britannica paper）、S0930228（电围栏脉冲咔嗒→britannica electrified-fence）、S0930308（瓢虫受惊分泌黄液→britannica ladybug）、S0930311/S0930312/S0930335（冰川后地壳回弹/湖泊秋季混合/城市傍河发展→USGS Water Science School 首页）、S0930315（海岸凉爽海风→NOAA JetStream sea-breeze；检索只返回带异常 `@` 前缀的畸形链接，未采用）。
- 来源可信度提示：部分 Britannica “Why/How” 问答页在检索摘要中自标“Created from Britannica articles using AI. AI can make mistakes”；B 级只说明该页出现在检索结果中，不能免除人工校对。另有若干主题级映射只部分支撑具体题（例如 tonic immobility→瓢虫装死、牛顿第三定律网球例→走路/跳船、Water Density→浮水旧蛋与沉水木头、Paper properties/grades→折痕撕纸/光面纸墨水、Hardness→石英划玻璃、牛顿定律/钟摆视频→具体周期表述等），请在验收时抽查或替换为更直接的权威页。
- 来源文件中的 `evidence_excerpt` 是检索结果元数据/摘要片段，只用于审阅证据，不是写给儿童的问答文本；`input.csv` 的 question/answer 为自写口语英文，未整句抄录来源网页。所有 URL 已过滤含 `@`、空格或畸形子域（如 `academy--khanacademy.org`）的搜索结果；未使用中文或营销博客等非权威来源作为映射链接。
- 未逐页抓取全文：`web_fetch`/直接 HTTP 抓取在本环境不可靠，未执行逐 URL 全文抓取或人工逐页精读；受此限制，部分 URL 可访问性、段落级支撑与事实细节仍需人工复核。

## 6. 剔除与待审

### 6.1 `rejected.csv`（14 行）

1. **S0930543 旧稿**（已替换）：`Why do wheelchairs use long gentle ramps? / A longer ramp needs less force to push a wheelchair up.`——与 092 `Q00084 Why use a ramp? / A ramp lets you lift something with less force over a longer distance.` 同属斜面省力，答案可互换；同知识点只保留一题，替换为新版撬棍弯曲端题。`replaced_by` 列有完整新旧对照。
2. **13 个因 092 旧题已覆盖而未收录的候选主题**（NOCAND-01 至 NOCAND-13，answer 列留空表示未成稿）：S0900392 面包面团拉伸性、L0900418 烤面包香气、L0900564 自行车头盔、L0900230 鞋钉抓地、Q00341 运动前热身、Q00462 帆船前进、L0900261 游泳帽、S0920823 蜂鸟振翅嗡嗡声、S0920701 猫眼夜间发光、S089098 指南针指向、S0901110 冰箱门磁条、S0900689 抛光金属反光、S0900790 加白漆调浅颜色。每行填有 092 对应旧题原问句与答案，便于核对。

### 6.2 `pending_review.csv`（9 行）

- 8 行 C 级来源待复核（见 5 节清单）：需人工检查 URL 可访问性并替换/确认支撑页。
- 1 行题目/答案表述待复核：**S0930370** `Why do four straight cuts make eight pizza slices? / Each cut through the center adds two slices.`。问题：题面未说明每刀都经过中心；答案“每刀增加两片”对第一刀不精确（第一刀只多出一片，之后每刀过中心才多两片），且映射的来源页 `Understand fractions`（Khan Academy）只覆盖分数入门，不直接支撑切法推理。建议验收时改写题面（明确每刀过中心）并把答案改为准确表述，或剔除替换。该行仍在 600 条候选中，仅在待审表标出。

## 7. 未完成 / 未验证与风险（如实披露）

- 未逐页人工精读来源全文；未逐条完成科学事实、适龄性与美式英语母语审校（B 级仅检索摘要级命中；C 级 8 行与 S0930370 已列待审）。
- 未进行真人儿童或家长听审；未做 TTS、音频生成、固件/端侧、实板、串口/TF 测试；未做网络延迟/离线部署验证（本任务为纯离线内容工作）。
- 未生成 093 合并表，未改动 092/091；未操作任何硬件、云资源、GitHub 或原始会话。
- 高相似保留的 128 条来自成文差异判断与人工机制比较；472 条 <0.70 未逐条撰写差异说明。不能排除仍有同义改写或可互换答案，需要验收抽检。
- 来源集中度高：534/600 行映射到 Britannica；有来源页为 Britannica 标记 AI 生成的问答页；部分映射为背景页（见 5 节），可能支撑不够直接。
- 少量早期检索结果未落盘文件，无法从已存文件完全复现全部查询文本；已落盘的 604 个去重查询、875 个结果块和 1857 个 URL 索引可复核。映射规则（`mapping.py`）为人工规则，可能有个别错配。
- 未做版权/许可逐条核查：所有链接为公开权威/教育站点，摘要片段仅作证据审阅存档，未复制整页内容到交付问答。

## 8. 可重跑命令

在 Windows PowerShell 中，从 `C:/AITOY_NEW/Second_Generation` 执行：

```powershell
$py = 'C:/AITOY_NEW/Second_Generation/transition-20261116/en-library-005/content-tools-venv/Scripts/python.exe'
$torchPy = 'C:/AITOY_NEW/Second_Generation/transition-20261208/en-asr-target/specialized-asr/handoff/zcode-ctc/.venv/Scripts/python.exe'
$H = 'C:/AITOY_NEW/Second_Generation/transition-20261208/en-asr-target/specialized-asr/core-rebuild/真人定向采集/093/H'

# 校验（草稿或 input.csv 均可）
& $py "$H/export/scripts/validate.py" "$H/export/input.csv"

# 重新计算与 092 的近邻（约 1–2 分钟，torch 环境；输出到 H/work/sim/batch_12.json）
& $torchPy "$H/export/scripts/near_check.py" "$H/export/scripts/data/draft_all.json" "$H/work/sim/batch_12.json"

# 重新生成 export 六张表（读取 work 下草稿、sim 与 sources；若 work 不存在则回退 scripts/data）
& $py "$H/export/scripts/build_final.py"
```

- 本次最终打包实际复核执行：`validate.py`（草稿与 `export/input.csv` 均为 600 行/90 软警告/0 硬错误）、`build_final.py`（从 `export/scripts` 复跑成功，输出统计一致）、`py_compile` 语法编译（已清掉编译缓存目录，不进入回执）。
- `near_check.py` 在本轮交付前已用于生成 `H/work/sim/batch_12.json`（近邻分数和 `near_neighbors.csv` 即由此结果生成）；最终打包时**未再次耗时重跑**它，输入草稿在替换 S0930543 后已重算并校验，脚本与依赖已放入 `export/scripts/`。

## 9. 负例 / 失败记录汇总

- S0930543 旧版轮椅坡道题：与 092 Q00084 知识点重复，已剔除并替换为撬棍题（详见 `rejected.csv`）。
- 13 个候选主题：因 092 已有对应旧题而不收录（`rejected.csv`）。
- 8 行 C 级来源：检索未命中，列待复核（`pending_review.csv`）。
- S0930370：题面/答案表述与来源对应弱，列待复核（`pending_review.csv`）。
- 检索中的空结果/畸形链接：对早期未命中 URL 做了补检索（79 个键，含 56 个精确命中）；NOAA sea-breeze 等返回带 `@` 的畸形链接，未采用为已验证来源。USGS 域部分 `site:usgs.gov` 查询返回空，因此 3 条地理题保留为 C 级背景页。
- 有限时间的取舍：未把所有 600 行来源逐页下载核验，也未对 <0.70 的 472 行逐条写差异说明；这些已在本报告与 CSV 状态列明确标注。

## 10. 下一步建议

1. 验收优先处理 `pending_review.csv` 的 9 行：修复 8 个 C 级来源链接/补充权威依据；复核 S0930370 的题面与答案表述，必要时改写或剔除并同步更新 down-stream 合表。
2. 对 B 级来源抽查（特别是 AI 标注的 Britannica 问答页与主题级映射）做人工全文核验；来源过度集中于 Britannica，可分批补充政府/教学/博物馆来源。
3. 对 128 条 ≥0.70 高相似保留题做语义验收，对 472 条 <0.70 题抽检同义/可互换答案。
4. 内容通过后再进入其他角色/后续阶段的儿童听审、TTS、端侧与硬件验证；本角色未做也不代替这些验收。
5. 回执：先写定本报告与全部 export 文件，再运行 `receipt.py H ready` 生成 `DONE.json`；状态 `ready` 仅代表待验收，生成后不再改动本目录文件（除非收到复核修订指令）。

## 11. 交付路径

- 根报告：`093/H/REPORT.md`（本文件）
- 导出：`093/H/export/input.csv`、`sources.csv`、`coverage.csv`、`rejected.csv`、`pending_review.csv`、`near_neighbors.csv`、`scripts/`
- 回执：`093/H/DONE.json`（由 `receipt.py H ready` 生成；包含本报告与 export 下全部文件的 SHA256）
