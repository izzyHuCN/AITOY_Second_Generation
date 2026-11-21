# 真人 ASR 失败归因诊断（ASR-DIAG-001）

日期：2026-11-19　范围：只读 `english\output\asr-captures`，未开设备、未改 english/、未调用麦克风。
脚本：`diagnose_captures.py`（声学指标）、`recall_margin.py`（三域匹配召回）、`matching_power.py`（单域对照）。
产物：`report-001/captures.json`、`report-001/recall_margin.json`、`report-001/matching.json`。

## 1. 数据

26 条 WAV 全部来自 3 个采集会话：

| 会话 | 条数 | 性质 |
|---|---|---|
| `89373eaf03bc4c03b85b675aa6999177` | 16 | 真人（`recording_opt_in:true`、`local_only:true`） |
| `a6d3498015fc4992b072389ac40fd09b` | 9 | 真人 |
| `SELFTEST_SYNTHETIC_1b425c09…` | 1 | 合成自测（0.06s 空录音，不计入结论） |

无参考文本（每条 `correct_reference_transcript_supplied:false`），所以下文的"该识别成什么"按语义人工判定，不假装是标注集。

## 2. 声学指标：录音本身没有毛病

| 指标 | 实测 | 判断 |
|---|---|---|
| 说话帧电平 | −18.5 ~ −31.0 dBFS | 正常（不削波、不虚） |
| 峰值 | 0 个 digital-rail 采样 | 无削波 |
| 噪声底 | ≈ −96 dBFS | 极干净（静音段近乎数字零） |
| SNR | 64.9 ~ 77.3 dB | 远高于需要 |
| 首静音 | 120 ~ 280 ms | 正常 |
| 尾静音 | 980 ~ 1200 ms | 与 1.2s 句末判定吻合 |
| 端点截断 | 仅 1 条带 `endpoint_cut` | 不是主因 |
| PC 上 ASR RTF | 0.06 ~ 0.07 | 与 PC 侧算力无关 |

这组数据支持此前的判断：先做体验与匹配层，不要先调端点/增益。录音、增益、端点、降噪都不是瓶颈。

## 3. 转写错误长什么样

功能词基本正确，稀有内容词被系统性地按音拼错：

| 实际说的 | 转写 | 现象 |
|---|---|---|
| play Hotel California | `play hone califonnia` / `blay home tow california` / `play hunaeu califonnia` / `play honta canifuia` / `play hotel califonnia` | California 五次五种拼法，无一次拼对 |
| what is Christmas | `what is cremas` / `wadees cresmas` / `wat is crez mass` / `w is craz mass` / `wad is craz mass` / `w christmas` / `wot cras mas` / `one is eight` | Christmas 八次八种拼法 |
| play The Fir Tree | `play a fair tree` | fir → fair（同音） |
| play The Little Match Girl | `play de lito match grow` | 严重走形 |
| play The Peach Boy | `play the peach boy` | 正确 |
| yes | `yes` | 正确 |

结论：模型在声学上听对了音，只是词表里没有这些专名、且不纠正拼写。这不是"识别不出来"，是"识别成了音近拼写"。

## 4. 为什么现役匹配层 0 命中

现役两道匹配都是字面/词集规则：

- `C:\AITOY_NEW\Second_Generation\english\router.py:39-117`：Jaccard ≥ 0.8 且领先 ≥ 0.18（词集合比较）
- `C:\AITOY_NEW\Second_Generation\english\media_names.py:62-134`：模糊 ≥ 0.88 且差值 < 0.06

对 `play hotel califonnia`：词集 {play, hotel, califonnia} 与 {hotel, california} 的 Jaccard = 1/4 = 0.25，远低于 0.80。所以转写只差一个字母也一样播不出来。这解释了"十句成一句"：唯一成的那句（`play the peach boy`）恰好拼写完全正确。

## 5. 三域匹配实验（同样的 26 条，只换匹配算法）

候选池按域切开：music 160 条（81 曲 + 别名）、story 322 条（61 篇 + 别名）、intent 493 条（预编话术）。打分 = 字符相似（全文 + 末尾 1–4 词窗口取最大）+ 音素键加分。

| 转写 | 目标 | 音乐域 top1 | 故事域 top1 | 结果 |
|---|---|---|---|---|
| play hotel califonnia | Hotel California | 0.94 | 0.48 | R@1，margin 0.46 → 可直接播 |
| play hone califonnia | Hotel California | 0.84 | 0.47 | R@1，margin 0.37 |
| blay home tow california | Hotel California | 0.80 | 0.50 | R@1，margin 0.30 |
| play hunaeu califonnia | Hotel California | 0.73 | 0.47 | R@1，margin 0.26 |
| play honta canifuia | Hotel California | 0.60 | 0.43 | R@1，margin 0.17 → 应确认 |
| play a fair tree | The Fir Tree | — | 0.94 | R@1 |
| play de lito match grow | The Little Match Girl | — | 0.75 | R@1 |
| play the peach boy | The Peach Boy | — | 1.00 | R@1 |
| what is christmas | 节日问答 | — | — | R@1（需域判定，见下） |
| what is cremas | 节日问答 | — | — | R@2 |

R@1 = 10/12，R@2 = 12/12（12 条有明确目标的样本）。同一批录音，换匹配规则就从"1 句成功"变成"10 句第一候选就正确、2 句进前二"。

## 6. 两个必须一起解决的结构问题

1. 域必须先判、再匹配。`what is christmas` 在音乐域拿了 0.81（匹配到 White Christmas）、在故事域 0.69——不切域的话，"问节日"会被当成"点歌"。这正是一代 013 批次"对目录外语音强行配题"的同一个病根。
2. 低分必须允许"不答"。`what is cremas` 的意图域 top1 只有 0.62，还错误地指向 `Whales are mammals`——这就是"强行配题"。需要一条规则：top1 < 0.70 且 margin < 0.10 → 不答题，改问"再说一次 / 是这个吗"。

## 7. 结论（给软件方案的 3 条改动）

| # | 改动 | 依据 | 风险 |
|---|---|---|---|
| D1 | 匹配层换成"字符+音素"打分，替换词集 Jaccard 与 0.88 硬阈值 | §4 §5 | 需回归 329 条预编话术，防误配 |
| D2 | 匹配前先判域（music / story / intent），域间不混比 | §6.1 | 需要意图模板清单；现役 493 条够起步 |
| D3 | 三档决策：可直接播（score≥0.85 且 margin≥0.25）/ 需确认（score≥0.60 且 margin≥0.15）/ 不答重问 | §6.2 | 确认词已有（compiled_responses 里的 yes/no 分支） |

不做的：不重训模型、不改端点、不加增益、不动降噪。这三条都不需要动 ASR 权重。

## 8. 复现

```/powershell
C:\AITOY_NEW\Second_Generation\english\.venv\Scripts\python.exe -B -X utf8 C:\AITOY_NEW\Second_Generation\transition-20261119\software-program\asr-diagnose\diagnose_captures.py
C:\AITOY_NEW\Second_Generation\english\.venv\Scripts\python.exe -B -X utf8 C:\AITOY_NEW\Second_Generation\transition-20261119\software-program\asr-diagnose\recall_margin.py
```

## 9. 落地验证：matcher v2 原型（离线，未进 english/）

脚本 `matcher_v2_eval.py`，直接对着 EN-ASR-014 已冻结的 45 条带标签 fixture 评测（16 条历史真人 + 7 条留出请求 + 20 条留出负例 + 2 条非语音）。同一考试卷，两种算法：

| 指标 | 现役（EN-ASR-014 baseline） | matcher v2 原型 |
|---|---|---|
| 请求类正确动作 | 9 / 23（历史 4/16、留出 5/7） | **18 / 23**（跨阈值确认另计） |
| 请求类覆盖率（有动作） | 9 / 23 | 19 / 23 |
| 负例误执行 | 0 / 22 | **0 / 22** |
| 非语音误动作 | 0 / 2 | 0 / 2 |

规则就是 §7 的 D1–D3，没有别的魔法：

1. 先验框架：必须以 `play/read/track/story/song` 起头；首词允许音近（`blay`→play 0.75）。
2. 否定 / 疑问 / 转述 / 推迟（no、not、what is、my brother、later）→ 直接判非请求。
3. 数字类（`track/story + 数字`）用"原文 + 音素"双通道匹配 1..100，**分数 <0.88 一律先确认**。
4. 标题类按"全文 + 末尾 1–4 词窗口 + 音素键"打分，三档：direct（≥0.85 且 margin ≥0.25）/ confirm（≥0.60 且 ≥0.15）/ reject。

救回来的典型：`play hone califonnia`、`blay home tow california`、`play hunaeu califonnia`、`play honta canifuia`（全部 → Hotel California）、`play a fair tree`（→ The Fir Tree）、`play de lito match grow`（→ The Little Match Girl）、`read the nightale`（→ The Nightingale）。

仍失败的 5 条，全部集中在**数字词被听坏**，不是匹配逻辑：

| 转写 | 实际 | 结果 | 说明 |
|---|---|---|---|
| `track aeion` | track eighty one | 未动作 | "eighty one" 被听成两个音节 |
| `track eeen` | track eighteen | 未动作 | 同上 |
| `track a tin` | track eighty one | 确认 M010 | 音素撞到 "ten"，已降级为"先确认"不直接播 |
| `stary w` / `story w` | story one | 未动作 | 信息已在 ASR 侧丢失，匹配救不回 |

**结论：下一杠杆在解码期词表偏置**（把 M001–M081 的 call name、1..100 的数字词、S001–S031 的标题做成热词），而不是继续改匹配。匹配层已经证明能把"音近拼写"救到 18/23。

> 该原型只在 `transition-20261119/software-program/asr-diagnose/` 下运行，**没有改 english/ 任何文件**。要真正生效，得把它接进 `english/router.py` 与 `english/media_names.py`——这需要先确认 english/ 的写权限归属（见 SOFTWARE_MASTER_PLAN.md §6）。
