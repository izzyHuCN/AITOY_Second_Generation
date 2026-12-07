# 二代英文 AI 玩偶 — 软件总方向纲领

## 2026-12-06 执行优先级更新

本文件中旧版 ASR 判断和训练计划属于历史，不代表当前决策。依据用户最新要求，先把 Harness 已有 8000 步儿童语音模型接到旧 3.1 板验证，不先花费余额训练新模型。该历史模型现在只有主机测评证据，尚无本次旧板写入证据。文件9,776,704 B，当前板上ASR分区6MiB，不可直接放入。候选需在独立分区表中评估扩展空间，并校验应用/分区/模型回滚。故事稳定镜像保持演示基线。

旧 OCSC 26,099 句训练集必须作为可复用既有训练数据。新增<=1,000,000,000 B语音语料只作独立补充，用户允许在旧模型实板仍有明确缺口时再启动GPU训练。若旧模型在实板满足要求，新增模型训练可取消。新增训练语料预算与TF对话库容量分开核算。

Harness分两会话分别做旧训练产物/上板记录审计和新增训练候选语料审查。Zcode分两会话分别准备旧ASR板端隔离候选和新训练待命脚本。Codex唯一负责物理板、COM11、最终构建/烧录、镜像回退和结果验收。当前分工及冻结输入见 `transition-20261206/asr-overnight/LEGACY_BOARD_TEST_MAINLINE.md`。

日期：2026-11-19（v1，用户指令：配合 3.1 硬件继续完善软件，先立纲领再开工）
适用：`C:\AITOY_NEW\Second_Generation` 全部英文二代软件工作
上位约束：`transition-20261115/IMPLEMENTATION_ORDER.md`（用户批准的功能合同）、`AGENTS.md`、`transition-20261119/hardware-3.1-review/HARDWARE_3.1_DEFERRED_MEMO.md`（硬件兜底 8 条）

---

## 0. 一句话方向

把现在"能演示的电脑样品"，沿三级台阶推到"儿童能用、板子能跑、可量产"：

> **体验可用（W1） → 内容齐备（W2） → 端侧落地（W3） → 整机验收（W4）**

四条线并行推进，但**串行门禁**：W1 的 ASR 方案没定型前，W3 不做引擎移植（避免白搬）；W2 的入库标准没定前，不往卡里塞新故事。

---

## 1. 现状判断（只列事实，均带证据）

| 维度 | 事实 | 证据 |
|---|---|---|
| 软件形态 | **电脑 Tk 双按键样品**：真实 BabyTalk C ASR → 节日/故事/常识路由 → 真实 sanoTTS nano → 三槽有界 PCM。完全离线，无 LLM。**不是端侧固件** | `english/README.md`、`english/run.ps1` |
| 现役版本 | 内容 EN-USER-TEST-011（81 BGM / 61 故事）+ 运行时 EN-A1-035；544 项冻结自检 `passed=true`，912 条路由断言（2026-11-25） | `english/ACTIVE_CARD.json`、`english/reports/en-a1-035-567500194b0b49c9a8b0fb54fc5d9837/RESULT.json` |
| 用户已接受 | 故事/BGM 播放（2026-11-17 口头接受，范围限电脑样品）；034 stop→普通问答→continue 主流程（2026-11-25，范围限电脑样品） | `transition-20261117/en-review-012/USER_ACCEPTANCE.json`、`transition-20261121/en-a1-034/USER_ACCEPTANCE_034.json` |
| 用户未接受 | 真人 ASR（自报约 10 句成 1 句）、24 句对话、20 轮真人、15 分钟/1 小时实播、S3/实卡/儿童；034 边角真机证据（声学门阳性、同段二次暂停、音乐块末） | 同上、`transition-20261117/en-asr-013/CHECKPOINT.json` |
| 内容 | 61 篇现役；939 篇新稿已提取（未审、未入卡）；BGM 81/200（用户 2026-11-25 改目标；本轮先到 100，尚未执行），缺 119 | `transition-20261118/en-world-classics-review-005/`、`transition-20261117/en-library-1000/CHECKPOINT.json` |
| 端侧 | **零固件、零上板、零串口/烧录**；3.1 板硬件已就绪（6/6 必改落地） | `harness/*/DONE.json` 全部 `S3_accepted=false`、`HARDWARE_3.1_REVIEW.md` |
| 最近活动 | 11-19 起连续 EN-MATCH-015/016/017/018/019；11-20 10:1x 019 冻结通过（851 条路由断言），020 补正 PC demo 文案，021 修复“故事/TTS 播放中短按不报 I am listening”；022 增加受损数字点播的唯确认（`story to`/`stary to`）与标题阈值 .60；023 增加声学-only 数字救援（`stary w`/`story w`→S001 只确认），真实录音 resolved 18/24→20/24；024 在删除 `transition-20261117/` 后重建可复验基线（566→542 项，行为不变） | `transition-20261120/en-match-019/`、`transition-20261120/en-match-020/`、`transition-20261120/en-match-021/`、`transition-20261120/en-match-022/`、`transition-20261120/en-match-023/`、`transition-20261120/en-match-024/` |

**结论：真正的缺口不是"功能没写完"，而是"没在真实语音、真实板子上闭环过"。**

---

## 2. 目标（可验收，不写"尽量"）

| 编号 | 目标 | 验收口径 |
|---|---|---|
| G1 | 体验可用 | 真人 20 轮 ≥18 成功；控制/停止 0 错；**误执行 0**（低置信必须确认/重说，不许猜着执行） |
| G2 | 内容齐备 | 1000 篇审后入库 + 240 首 BGM；4GB 卡包冻结，内容 ≤3.35GB，8/16GB 兼容 |
| G3 | 端侧落地 | 3.1 板：BSP 自检全过 → 音频/ASR/TTS/TF 全链路 → 平均 RTF ≤0.5、可听停止 ≤150ms |
| G4 | 整机验收 | 15 分钟真实播放 + 1 小时反复切换无漏段/断流/内存增长；儿童听审；产测脚本可重复 |

---

## 3. 四条工作流

### W1 体验与 ASR（当前第一瓶颈）

- **现状**：自由 CTC 转写 → 整目录重评分（013）→ 确认（014 未部署）。用户实测约 10 句成 1 句；离线实验里"目录外 20 句"仍 100% 被强行配题（014 加门槛后 0 误确认）。
- **判断（2026-11-19 已用 26 条真实录音推翻初版判断）**：声学不是瓶颈。说话电平 −18.5～−31 dBFS、SNR 65～77 dB、端点 7/26 异常（见 `transition-20261119/software-program/asr-diagnose/ASR_DIAGNOSIS_001.md`）。真实瓶颈是**词表稀疏导致专名按音拼错**（California 五次五种拼法、Christmas 八次八种拼法）+ **匹配层用词集 Jaccard 0.80 / 模糊 0.88 硬阈值**（`english/router.py:39-117`、`english/media_names.py:62-134`），转写差一个字母即 0 命中。同批录音换成"字符+音素 + 域切分 + margin"打分后 **R@1 = 10/12、R@2 = 12/12**。
- **路线**：
  1. **已建诊断台**（`asr-diagnose/`，只读、可复算）：26 条真实录音 → 声学指标 + 转写错误分类 + 三域匹配召回。结论：不重训、不改端点、不加增益。
  2. **D1 匹配层换算法**（最高杠杆）：字符相似（全文 + 末尾 1–4 词窗口）+ 音素键（去元音/常见音变），替换词集 Jaccard 与 0.88 硬阈值。
  3. **D2 先判域再匹配**：music / story / intent 三个候选池分开打分，域间不混比（否则"问节日"会被当成"点歌 White Christmas"）。
  4. **D3 三档决策 + 拒识**：可直接播（score≥0.85 且 margin≥0.25）/ 需确认（≥0.60 且 ≥0.15）/ 不答重问（否则就是 013 的"强行配题"）。
  5. **域内偏置**（第二杠杆）：用 142 媒体名 + 1000 标题做解码/重打分偏置，带拒识门槛；离线 A/B 达标才部署。
  6. **兜底**（若仍不足）：收窄为"受限语法 + 确认流"，牺牲自由闲聊保点播/控制可用；换更强模型属合同变更，需用户批准。
- **门禁**：W1 达到"点播/控制意图 ≥80%、误执行 0"后，才允许把 ASR 方案搬端侧。

### W2 内容库与卡包

- **现状**：939 篇草稿已提取，适龄/权益/编辑/TTS 四项全未审；BGM 缺 159。
- **路线**：
  1. **自动初筛**（可离线跑）：长度/年级可读性/敏感内容红旗/8-gram 去重/引号与排版/分句与音素数/预计时长/OOV。
  2. **人工只审红旗**：按风险排序，用户或编辑只看前 10%。
  3. **入库流水线**：分级 → 编号 → 索引 → 原生预检（真实 nano 逐段）→ 卡包构建 → manifest/SHA。
  4. **BGM 入卡**：响度统一（-14 LUFS）、裁剪、命名、去重、来源登记；每 40 首一批。
- **门禁**：每批必须有"可播证明"（逐段真实 nano 预检 + 索引完整性），不许用"已下载"冒充"已入库"。
- **容量决策（2026-11-19 定：BGM 用 WAV 24k/16bit/mono，不用 MP3）**，实测依据：
  - `production_library/user-test-011/common/music`：81 首 WAV = 976.3 MB，均值 **12.05 MB/首 ≈ 4.19 分钟**；
  - 240 首 = **2.89 GB**；1000 篇故事（txt+index+segments，实测 0.235 MB/篇）= **0.23 GB**；合计 **≈3.12 GB**；
  - 4GB 卡（4,000,000,000 B ≈ 3.72 GiB，FAT32 可用 ≈3.9 GB）余量 ≈0.8 GB，**装得下**；
  - 选 WAV 的理由不是省空间，是**省掉端侧 MP3 解码器**（S3 CPU 与验证成本都省）；若日后扩到 2000 篇再改 MP3。
  - 采购时按实际容量复核：4GB 卡标称可达 3.7–3.8 GiB，低于 3.6 GiB 的杂牌卡不要。

### W3 端侧固件（3.1 板）

- **现状**：无产品固件，只有 vendor 参考移植。3.1 板：ESP32-S3-WROOM-1U-N16R8（16MB Flash/8MB PSRAM）、ES8311、FM8002A、4-bit SDIO TF、双键、灯板、TP4056/TPS61023/XB7608。
- **路线（B0→B4）**：
  - **B0 契约**：引脚映射 + 电源状态机 + 资源预算（本文档配套 `M31_BOARD_SOFTWARE_CONTRACT.md`）。
  - **B1 BSP 自检**：串口日志、TF 挂载、按键、灯板、电池/充电 ADC、ES8311 播放提示音、麦克风回采。**每项一个可串口打印的 PASS/FAIL。**
  - **B2 音频链路**：I2S 16k 入 / 24k 出，三槽有界 PCM，断流/欠载计数。
  - **B3 引擎上板**：BabyTalk C + sanoTTS nano 编译进 IDF，实测 RTF/内存/首声时延。
  - **B4 状态机**：按键/对话/故事/BGM/节日，与 PC 版共用**同一份行为规格与 golden cases**。
- **原则**：PC 是 reference implementation；固件不另起一套交互逻辑，跑同一套回归用例。
- **门禁**：B1 全 PASS 才进 B2；B3 实测 RTF ≤0.5 才谈整机。

### W4 验收与工具

- **测试卡机制**：每轮给用户一张"这轮测什么/怎么算过/失败怎么记"的卡，测完回收日志，自动出报告。
- **数据回流**：`-SaveASRSamples` + `holiday-live-events.jsonl` → 归因报告 → 下一轮修什么。
- **三级证据**：电脑 / 实卡 / 实板分开记，数字全绿不等于儿童体验接受。

---

## 4. 阶段与门禁

| 阶段 | 内容 | 出口条件 |
|---|---|---|
| **S1（本周）** | 基线复跑；ASR 诊断台 v1；低置信保护 v1；3.1 引脚/电源契约 + 固件骨架；内容初筛 v1 | 用户拿到"诊断报告 + 可测版本"；契约评审通过 |
| **S2（2–3 周）** | 端点/前端改进；域内偏置 A/B；24 句真人对话；内容首批 100 篇入库 | 点播/控制 ≥80%，误执行 0；100 篇可播证明 |
| **S3（3–6 周）** | 3.1 BSP 自检全 PASS；音频链路；BGM 第二批 | 板上串口全绿；音频无断流 |
| **S4（6–10 周）** | 引擎上板；状态机；15 分钟/1 小时实播 | RTF ≤0.5；无漏段/断流/内存增长 |
| **S5（10–14 周）** | 儿童听审；20 轮真人；产测；卡包冻结 | G1–G4 全部有证据 |

> 阶段是门禁不是日历；任何一项没证据就停在原地，不许"先宣称后补证"。

---

## 5. 用户怎么参与（测试即验收）

每轮只做三件事：
1. **按测试卡操作**（一般 10–20 分钟），不用刻意配合，正常说话即可；
2. **卡住/生气的地方直接说**（哪句、期望什么、实际什么）；
3. **保留日志**（`-Log`；需要时 `-SaveASRSamples`，只存本地、不上传）。

我会把每轮结果写成：通过项 / 失败项 / 归因 / 下一轮改什么。**没有你的实测，任何"通过"都只算工程自检。**

---

## 6. 分工与写权限（需用户确认一次）

- 用户 2026-11-19 指令：本会话接管软件主线（`english/`、新 `firmware/`、新 `transition-20261119/*`）。
- 03 会话（01a1d833…）转为**只读参考**；若用户要 03 继续写，明确说一声即切换，避免并发写。
- 主会话继续负责：根文档、transition 证据、Harness 任务单、硬件对接。
- 禁止并发写同一文件；不动一代/共享 coordination/Next-Lab/应用原始会话；不开麦克风/串口/烧录，除非本轮明确授权。

---

## 7. 不可协商的硬约束

1. 模型钉死：BabyTalk `25c9a73b…`、sanoTTS `18e26b2b…`、nano `en_us_e12nano`；vendor 原件不动。
2. 完全离线，不用云/系统 TTS/固定转写冒充。
3. 3.1 硬件兜底 8 条直接进代码（VBUS 静默、限幅 1W、播放关麦、原子 NVS、日期低置信、日志落 TF、欠压保守、灯板 ≤400mA）。
4. 4GB FAT32、兼容 8/16GB；不凑容量。
5. 不删断言换绿；不改历史冻结；新修复另建 EN-* 批次。
6. 未实测不上板宣称；PC RTF 不等于 S3。

---

## 8. 风险与对策

| 风险 | 概率 | 对策 |
|---|---|---|
| 固定小模型在儿童语音上就是不够 | 中高 | 域内偏置 + 确认流；仍不足则收窄语法；最后才谈换模型（合同变更） |
| 端侧 RTF 不达标 | 中 | B3 先实测；降级预案：段长 3s、BGM 降采样、TTS 预合成高频句 |
| 939 篇审查耗人力 | 高 | 自动初筛 + 红旗排序，人工只看 10%；分批入卡 |
| BGM 4GB 不够 | 中 | S1 用实际清单核算；必要时 MP3 或减曲目（用户已同意 200 首弹性） |
| 3.1 遗留硬件问题 | 低（测试板） | 软件兜底；正式版 3.2 修 |
| 双实现漂移（PC/固件） | 中 | 单一行为规格 + golden cases 双跑 |

---

## 9. 第一批（S1）任务单

| # | 任务 | 产出 | 门禁 |
|---|---|---|---|
| S1-1 | 基线复跑（只读） | `run.ps1 -Check` 报告 + 冻结快照 | 565 项全绿 |
| S1-2 | ASR 诊断台 v1 | **完成**：`transition-20261119/software-program/asr-diagnose/ASR_DIAGNOSIS_001.md` + 可复算脚本 | 26 条真实录音已归因，R@1 10/12 |
| S1-3 | 低置信保护 v1 | **第一档**（EN-MATCH-015）：三档决策 + 否定/推迟/数字守卫，只问不播；**第二档**（EN-MATCH-016）：节日问句音近容错；**第三档（EN-MATCH-018）**：修复 halloween 尾音 g（`hollow wing`/`hllowing` 可修）、`bye`/`by` 告别别名、`play christmas music` 直接起播 M001、播放中短按两段式打断（"I am listening."）；**第四档（EN-MATCH-019）**：一次短按完成“停当前活动 + I am listening + 收音”，并补 `helo/hallo/hulo/kalo` 等整句问候修复；**第五档（EN-MATCH-021）**：音乐/故事/TTS/开场提示播放中的短按全部走同一提示路径，不再只有第一次音乐打断有提示；**第六档（EN-MATCH-022）**：受损数字点播（`story to`/`stary to`/`story number to`）只进入 `media.number_confirmation`，确认后才播；标题确认阈值 .62→.60，救回 `play honta canifuia`→M043；`track a tin` 等非数字体仍不进确认；报告 `transition-20261120/en-match-022/EN_MATCH_022_REPORT.md`；**第七档（EN-MATCH-023）**：文本 body 已坏但声学可分的短数字请求（`stary w`/`story w`）走 `number_acoustic`，只问确认；弱证据 `track aeion`/`track a tin` 仍拒；报告 `transition-20261120/en-match-023/EN_MATCH_023_REPORT.md` | 45 条 fixture 18/23、播错 0；节日 4/4 变体进 meaning、4 条近词不进；`run.ps1 -Check` 860 项绿（024 基线 542 冻结）；19 项 unittest 全绿 |
| S1-4 | 3.1 契约 + 固件骨架 | **已写**：`M31_BOARD_SOFTWARE_CONTRACT.md` + `firmware/`（未编译，本机无 ESP-IDF） | 契约评审 + 可编译 |
| S1-5 | 内容初筛 v1 | 939 篇风险分级 + 可入库候选清单 | 用户/编辑可据此抽审 |
| S1-6 | 匹配层 v2（新增，D1–D3） | **第一档**（音节骨架 + 句尾窗口 + 三档）；**第二档**（EN-MATCH-017）：声学二次意见；**第三档（EN-MATCH-018）**：数字头模糊阈值 .75→.70 并加 `st`/`tr` 守卫，`NUMBER_MIN_PER_FRAME` −.40→−1.00、margin .40→.30；4 条真实 `story two` 变体全部确认 S002，`track aeion`/`track a tin`/`sorry to` 仍拒。**第四档（EN-MATCH-019）**：数字候选加正文相似度 .55、长度比 .60 门限；`starry to` 选 S002，`track aeion` 仍拒；**第五档（EN-MATCH-022）**：受损数字只确认、标题阈值 .60；**第六档（EN-MATCH-023）**：声学-only 数字救援，真实录音 resolved 20/24、播错 0 | 误配 0、点播召回 ≥85%（fixture 18/23；真实录音 20/24） |

**执行顺序（2026-11-20 10:0x 修订）**：S1-1 ✅ → S1-4 ✅（未编译）→ S1-2 ✅ → S1-6/S1-3 第一档 ✅ → S1-3/S1-6 第二档 ✅ → S1-3/S1-6 第三档（EN-MATCH-018）✅ → **S1-3/S1-6 第四档（EN-MATCH-019：一次短按/问候修复/story two 文本门限）✅** → **S1-3/S1-6 第五档（EN-MATCH-021：每一次可听打断都说 I am listening.）✅** → **S1-3/S1-6 第六档（EN-MATCH-022：受损数字只确认、标题阈值 .60）✅** → **S1-3/S1-6 第七档（EN-MATCH-023：声学-only 数字救援）✅** → **D 长时稳定性（20 轮 / 15 分钟，用户执行，下一项）→ S1-5 内容初筛**。

**2026-11-19 晚更新**：EN-MATCH-015 已落地并冻结（`FROZEN_RUNTIME_015.json`，565 项 + 7 条三档断言，`passed=true`）；013 冻结保留为历史基线。

**2026-11-19 22:5x 更新**：EN-MATCH-016 已冻结（`transition-20261119/en-match-016/FROZEN_RUNTIME_016.json`，565 项 + 7 条三档 + 11 条节日修复断言，`route_checks=823`，`passed=true`）；真机 report-002 暴露的"同一句第一次`what is craz mas`、第二次正确"已由音近容错兜住。下一步优先级不变：**解码期热词偏置**（解决 `track aeion`/`track eeen`/`stary w` 这类信息丢失），再做 S1-1 整机基线复跑与真人 24 句。

**2026-11-19 23:4x 更新（EN-MATCH-017 完成）**：声学二次意见已冻结（`transition-20261119/en-match-017/FROZEN_RUNTIME_017.json`，**566 项** + 7 条三档 + 11 条节日 + 12 条救援断言，`route_checks=830`，`passed=true`）。16 条真实录音：**0001/0002 由 reject 变 confirm S001**，其余 13 条不变；22 条守卫在乐观打分器下 0 误救援；45 条 fixture 与 016 完全一致。**关键教训：短语分的尺度随 DLL profile 变化**，阈值只能在现役 compiled 二进制上校准（legacy 上"标题可救"的结论已作废）。因此 S1-6 到此为止——**匹配/救援层已到天花板，再往上必须动 ASR 侧**（受限语法、或换更强模型＝合同变更）。下一步按用户批准的 D：20 轮 / 15 分钟长时稳定性，然后 S1-5。

**2026-11-20 00:3x 更新（EN-MATCH-018 完成）**：本轮按用户 53 段真机日志修了 5 类问题，全部冻结（transition-20261120/en-match-018/FROZEN_RUNTIME_018.json，**566 项**，route_checks=844，passed=true，freeze_sha256=0f6add2a…e45f）：
1. **halloween**：不是“圣诞/万圣分开做”，两套卡一直同时加载；真因是 holiday_word_repair 对 “hollow wing”/“hllowing” 的尾音键以 g 结尾、endswith(‘n’) 误拒。改为去尾 g 后再比，4/4 变体进 halloween.meaning.1，4 条近词不进。
2. **短按打断**：播放中短按→停声并真实合成 “I am listening.”（1.461s、rtf .0074、slot 70KB）；再短按→进对话。Controller 两段式已被冻结断言覆盖；长按/收音短按行为不变。
3. **play christmas music**：从按钮教学改为直接起播 M001（White Christmas）；halloween 无专属曲仍按钮提示。
4. **bye/by**：SLEEP 增加 by、good by 等，4/4 走 goodbye 语音。
5. **story two**：数字头模糊阈值 .75→.70 + st/tr 守卫，per-frame −.40→−1.00、margin .40→.30；4/4 真实录音确认 S002；track aeion / track a tin / sorry to 仍拒。
45 条 fixture 回归与 017 完全一致（resolved 16/23、播错 0、负例误执行 0）；21 项 unittest 中 2 项因用户 demo 占用 english/output/demo.lock 报错，关闭 demo 后可复跑 21/21。**下一步：用户按测试卡做 20 轮真实对话 + 15 分钟长时稳定性；然后 S1-5 内容初筛。**

**2026-11-20 10:0x 更新（EN-MATCH-019 完成）**：按用户 09:36 指令修三项体验，冻结 `transition-20261120/en-match-019/FROZEN_RUNTIME_019.json`（**566 项**，route_checks=851，passed=true，freeze_sha256=2e23a0a7…a5d4）：
1. **一次短按**：播放中短按→`_cancel` + `talk=True` + `mode='interrupted'`，播完 `I am listening.` 后直接收音；不再要求第二次短按。长按只开关不变。
2. **基本问候**：`hello` 本身已是 `identity.hello`；真机失败是 ASR 把 hello 听成 `helo/hallo/hulo/kalo`。新增闭集整句问候修复，这些变体返回 `social.greeting`，不吞命令、不覆盖库答案。
3. **story two**：数字候选增加正文相似度 `.55`、长度比 `.60` 门限，`starry to` 在真实 wav 上选 S002；`track aeion` 仍拒，乐观打分器 0 误救援。
4. **测试**：17 项 unittest 全绿；`run.ps1 -Check` 851 项通过；未开设备、未做真人/儿童验收。
**下一步不变：用户启动 20 轮/15 分钟真机；ASR 替代方案由用户决策（Oído v2 有非商用许可/无儿童数据/实时余量小三项硬约束，不换模型的域内微调+语法约束是低风险路径）。**

**2026-11-20 10:1x 更新（EN-MATCH-020 文案补丁）**：019 的 PC demo 顶部仍写“再短按进入对话”，与设备行为不一致。020 只改 `english/holiday_app.py` 提示与 `english/run.ps1` 检查指向，冻结 `transition-20261120/en-match-020/FROZEN_RUNTIME_020.json`（566 项，route_checks=851，passed=true，freeze_sha256=cbcf382f…181a）；新增 `en_match_020_ui_copy=true` 断言，运行逻辑未变。

**2026-11-20 10:2x 更新（EN-MATCH-021 打断提示补全）**：10:23–10:24 真机日志显示，音乐播放中第一次短按有 `interrupt_notice`，但故事/TTS 回复播放中短按只静默取消并开麦。021 把 `music/speaking/opening` 的可听打断统一设为 `mode='interrupted'`，由 runtime 的 `_interrupt_notice()` 播 `I am listening.` 后再收音；listening 短按仍提交，长按仍只开关。冻结 `transition-20261120/en-match-021/FROZEN_RUNTIME_021.json`（566 项，route_checks=851，passed=true，freeze_sha256=cd41c747…ece3）；18 项 unittest 全绿，新增 `en_match_021_every_interrupt_notice=true`。

**2026-11-20 17:2x 更新（EN-MATCH-023 声学-only 数字救援）**：A/B 先排除了 noisy int4——25 条真人录音中 noisy 修复 0 条、弄坏 1 条（`play honta canifuia`→`play hometa tanfonia`），且该批 SNR 约 70dB，不是板载噪声集，故现役 clean int4 保持。023 只在 `hotword_spot.propose()` 加一条声学-only 分支：文本候选为空、body 去空格 ≤5、至少 2 个数字候选、原始分差 ≥8.0、per-frame ≥−.30、跨度覆盖通过时，返回 `mode='number_acoustic'`，由 `rescue()` 走 `ask_media` 只问 yes/no，绝不直接播放。25 条真人录音中 `stary w`/`story w` 由 unclear 变 S001 确认（per −0.12/−0.062，margin 0.454/0.344），`track aeion`/`track a tin` 仍 unclear；resolved 18/24→20/24（83.3%）、播错 0；45 条纯文本 fixture 仍 18/23。冻结 `transition-20261120/en-match-023/FROZEN_RUNTIME_023.json`（566 项，route_checks=863，passed=true，freeze_sha256=854ee949…e33c）；20 项 unittest 全绿；新增 `en_match_023_acoustic_number_rescue=true`。未开麦克风/声卡/串口/烧录，S3/儿童未验收。

**2026-11-20 18:0x 更新（EN-MATCH-024 清理后基线）**：删除 `transition-20261117/` 后，023 冻结清单中的 24 个该目录文件缺失，`run.ps1 -Check` 报 `Frozen input mismatch`。024 只清理冻结清单（566→542），不改运行时/内容/阈值；`english/run.ps1:19-20` 改指 `verify_runtime_024.py`。复验 `passed=true`、route_checks=863、freeze_sha256=`1e3acdfa…fb71`、`en_match_024_cleanup_baseline=true`；023 保留为不可再验的历史基线。

**2026-11-20 18:1x 更新（A2 儿童英语数据只读调研）**：公开数据中**没有**“6–9 岁 + 玩具喇叭 + 房间噪声”的现成语料。可商用的只有 LDC 三件套（MyST 473h/8–11 岁/近讲按键、CSLU 1100 人/5–16 岁/孤立词为主、CMU 76 人/6–11 岁朗读），均需付费签协议，价格与合同正文未取得；Jibo Kids（4–6 岁远场）无 LICENSE 不可商用；CHILDES 为 CC BY-NC-SA 禁商用；speechocean762 为 CC BY 4.0 但中国 L1 朗读；Common Voice 为 CC0 但年龄只有 `<19` 粗档。结论：**A2 的 100–300 句域内录音无法用公开数据替代**，公开数据只做初始化/对照。报告 `transition-20261120/asr-a-002/DATA_SOURCES.md`、`SOURCES.json`；未下载数据、未训练、未开麦克风/声卡/串口。

**2026-11-21 15:4x 更新（EN-A1-025：A1 语法约束 + good night 专用关闭）**：应用 `transition-20261121/a1-grammar-001/a1_grammar.patch` 后，A1 的 44/44 离线检查通过；本次把 `holiday_runtime.py` 的 good night 路径补齐：`good night/goodnight/night night/good nite` 在 `router.SLEEP` 中命中后，对话层返回 `action='goodbye'` 且 `goodnight=true`，runtime 用 `_goodnight_notice()` 播 “Good night! Sleep well.” 后静默关 talk；普通 `goodbye/bye/see you` 仍走通用 close。新增 `transition-20261121/en-a1-025/`：`FROZEN_RUNTIME_025.json`（542 项）、`verify_runtime_025.py`、`make_freeze_025.py`、`make_verifier_025.py`；`english/run.ps1:19-20` 改指 025。复验 `passed=true`、`route_checks=896`、`freeze_sha256=a5adf0f8…e4b7`、`en_a1_025_basic_conversation=true`、`en_a1_025_grammar_bounds=true`、`en_a1_025_goodnight=true`。独立 runtime 状态测试：正常完成→`talk=false/mode=idle`，短按取消→`talk=true/mode=listening` 且不关机。未开麦克风/声卡/串口/烧录，未做儿童/S3 验收；good night 文案运行时合成，首句延迟未实测。

**2026-11-24 10:5x 更新（EN-A1-030：有限告别词形、Talk 精确路由与 barge-in 诊断采样）**：029 的 2026-11-24 真机会话 e4691990 中，BGM 的 by byay/bye by/bu bay/good byy/good byye 未命中，故事 stop 被写成 stock、continue 被写成 d/do/dog；Talk 连写 byebye 也没有路由。030 在 bargein 的有限 Goodbye 白名单补 5 个实测词形，Router.SLEEP 精确加入 byebye，并给 BargeInMonitor 增加干净/参考音频缓存：每帧保存 raw/clean/reference，_finish 记录 raw_rms/clean_rms/reference_rms/duration_s/reference_samples/aec_available，在 --save-asr-samples 下写 bargein_NNNN_generation_G_raw/clean/reference.wav 与 manifest；未 opt-in 不写文件、不发 saved 事件。030 不改变 AEC 抵消算法、不把 stock/do/dog/ba ba 收作命令，bye byye 仍为 None。冻结 transition-20261121/en-a1-030/（FROZEN_RUNTIME_030.json 543 项、verify_runtime_030.py、两个生成器、en_a1_030.patch 15,110 B）；run.ps1 改指 030。复验 passed=true、route_checks=912、freeze_sha256=5080e45a…cf76、en_a1_030_farewell_variants/aec_diagnostics/sample_manifest 全 true、devices_opened=false。真实静音/BGM/故事三场景与 S3 仍未验证；030 只补逻辑与诊断，不宣称声学通过。

**2026-11-24 16:2x 更新（EN-A1-031：故事确认、控制词护栏与有限命令词形）**：6c44388a 真机会话中五句故事请求（tell me a creesman story / beaecreasa story / tell me a crest mast story / tell me a creeseman story 及重复）全部 fallback.unclear；coneu 被 MediaNames 裸模糊匹配成 Color One 确认；stopb 未进 Stop、by bye r 未进 Goodbye；starry to 被模糊标题劫持成 The Little Match Girl。031 在 holiday_dialogue 的 generic 之后、ASR fallback 之前加入 stories.asr_confirmation（排除 crema/crime/cross 与 wh 问句，yes 才起播，清洁 generic 不变）；media_names 新增 control_like 有限护栏，在精确标题之后挡住 stop/continue/byebye 近音的模糊候选，并让 catalog_number_repair 命中先返回 None；hotword_spot 对 not title 的声学救援候选体加同一护栏；router STOPS 加 stopb、SLEEP 加 by bye r；bargein 有限加 stopb/coneu/comtenu/bybyer。冻结 transition-20261121/en-a1-031/（FROZEN_RUNTIME_031.json 543 项、verify_runtime_031.py、两个生成器、en_a1_031.patch 15,058 B）；run.ps1 改指 031。复验 passed=true、route_checks=912、freeze_sha256=506b11e4…08ed、en_a1_031_story_confirmation/control_guard/finite_forms/starry_number 全 true、devices_opened=false；holiday_checks 22 项全绿。真实声学、032 的 barge-in 预录/阈值 A/B、S3 与儿童仍未验证；031 只保证逻辑与离线回归，不宣称声学通过。

**2026-11-24 18:0x 更新（EN-A1-032：barge-in 预录 240ms / 阈值 350 的 A/B）**：031 真机反馈仍指向播放中命令开头被截短。032 只把 barge-in 的预录从固定 4 帧改为可配 `pre_roll_ms`（默认 240，允许 20–400，非法值抛错），把播放中阈值从 450 调到 350；主麦克风阈值保持 450。`english/bargein.py` 的 `bargein_started` 记录 threshold/pre_roll_ms/pre_frames，`holiday_runtime.py` 与 `holiday_app.py` 透传，`run.ps1` 增加 `-BargeInThreshold` / `-BargeInPrerollMs`。冻结 `transition-20261121/en-a1-032/`（543 项、`FROZEN_RUNTIME_032.json` SHA256 `d3e8b156…c1dc`、`verify_runtime_032.py`）；复验 `passed=true`、`devices_opened=false`、912 条路由、`en_a1_032_bargein_preroll/runtime_wiring=true`，holiday_checks 22 项全绿。两轮真人电脑样品：A `450/80ms`（会话 29f8711f，19 段打断、6 条 voice_command、4 次 Goodbye）、B `350/240ms`（会话 e784f4f3，10 段打断、4 条 voice_command、3 次 Goodbye）；两轮均无错误事件，`stock/do/dog` 均未变成命令，故事确认均成功；B 未引入新的误触发。A/B 覆盖度不同，不能作统计结论；S3、儿童、20 轮/15 分钟长时仍未验证。报告 `transition-20261121/en-a1-032/EN_A1_032_REPORT.md`。

**2026-11-24 23:5x 更新（EN-A1-033：语音 Stop 的独立播放书签）**：20 轮验收会话 `b45ae35a66c947e4a8cc611da2d8c4c9` 暴露“语音 stop 只暂停当前 PCM，普通问题被 barge-in 吞掉，回答即丢位置”。033 按用户选定的 033B 改为逻辑书签：`speech_pipeline.py` 新增 `ResumeStorySegments`、`bookmark()`、音乐 WAV 采样 seek 与 `trim_start_samples`；`holiday_runtime.py` 的 `_voice_command('Stop')` 保存 `active_play` + 段/采样位置后取消 pipeline、flush sink，`_listen` 在书签存在时先判 `Continue`/`Goodbye`，其他句子正常对话且保留书签；故事恢复重合成原段并裁段首，音乐按采样恢复；新故事/新音乐/`bye bye`/任意长按 Talk 清书签，短按 Talk 仍播 `I am listening.` 且不清。冻结 `transition-20261121/en-a1-033/`（543 项、`FROZEN_RUNTIME_033.json` 110,652 B、SHA256 `a8330399…aa90`）；`holiday_checks` 27 项全绿，`run.ps1 -Check` `passed=true`、`devices_opened=false`、912 条路由、`en_a1_033_bookmark/resume/cleanup/music_listen` 全 true；最新报告 `english/reports/en-a1-033-a2588c51c3ff4e09bdebe60063dfd8c1/RESULT.json`。真人真机续播、S3、儿童与 20 轮/15 分钟未验证；报告 `transition-20261121/en-a1-033/EN_A1_033_REPORT.md`。

**2026-11-25 12:0x 更新（EN-A1-034：书签边界修复与受限声学 Continue）**：033B 真机会话 `2354eca860884ac8b402a092bbf28898` 走通了“stop → 普通问答 → continue”，但 continue 三次才生效；代码审计又复现两个位置错误：故事从 36,480 恢复再播 2,400 被记成 2,400（丢 trim 基址），音乐块末 360,000 被记成 240,000（丢 start+samples）。034 在 `speech_pipeline.py` 记录 `trim_start_samples` 并重写 `bookmark()` 的完成/未完成分支；在 `bargein.py` 加六候选受限声学门（continue/stop/good bye/bye bye/yes/no，按字符归一化，continue 最高且 score>=-1.35、margin>=0.4）；`holiday_runtime.py` 仅在 `paused_bookmark` 非空且路由为 `fallback.unclear` 时调用，命中 emit `acoustic_continue_rescue` 并恢复；正常对话、未暂停 barge-in、stock/do/dog/contain 等不进入。完整路由 267 段（15 正例/252 负例）：baseline 已由 `command_from_text` 命中 10，实际新增声学救回 5（cantiu/conini/cteno/contiue/contio），未解决 0、误救 0；独立六候选门 15/15 只是上限，不能当新增数。冻结 `transition-20261121/en-a1-034/`（543 项、`FROZEN_RUNTIME_034.json` 110,679 B、SHA256 `6a0d5737…baeb`、`verify_runtime_034.py` SHA256 `6E32F1E7…5F25`）；`holiday_checks` 29 项全绿，`run.ps1 -Check` `passed=true`、`devices_opened=false`、912 条路由、7 个 034 flags 全 true；最新报告 `english/reports/en-a1-034-586a7f6f8dfd40a192e0045388fb33d6/RESULT.json`。2026-11-25 12:19–12:26 真人会话 a892b79a63554522937dcca487e2f4f8 主链路已走通：stop→直接 continue、stop→普通问答→continue、再次 stop→continue、BGM stop→continue 均一次命中，书签无回跳；但 034 声学兜底本轮 0 次触发（四个 continue 都由 command_from_text 直接命中），音乐未停在块末、故事未在同一恢复段内二次暂停，这两个位置边界仍只有离线证据；儿童、S3、20 轮/15 分钟未验证。报告 `transition-20261121/en-a1-034/EN_A1_034_REPORT.md`。用户 2026-11-25 接受 034 电脑样品主流程，边角补测并入下一轮 20 轮/15 分钟；见 `transition-20261121/en-a1-034/USER_ACCEPTANCE_034.json` 与 `NEXT_ROUND_TEST_PLAN.md`。

**2026-11-25 18:5x 更新（EN-A1-035：正常对话覆盖、确认状态保留、声学二次判定与安全续播）**：16:28 会话 `ae87a33269194fbabd89539b567504f0`（1,232 事件，53 段主麦、26 次 fallback、11 次故事确认、2 次声学续播）暴露四个可复现问题：contain 被声学 Continue 救回并恢复音乐；play again/play a game/play hon ta 等非故事请求被问成 Christmas story；'yes the' 失败后 story_confirm 状态被清；hallowe 等部分节日词只认完整拼写。035 在 `bargein.py` 加 contain/content/country/count/cannot/can you 负词护栏与 `acoustic_continue_blocked`；`holiday_dialogue.py` 把 ASR 故事确认收窄为整词 story/stories、把 story_confirm/holiday_confirm 纳入 pending 快照、支持 christma/christm/hallow/hallowe/hallowee，并在 polite 分支前增加节日音乐早分支（play christmas music 直接起播 M001）；QA 从 24 topics/72 questions 扩到 60 topics/183 questions，精确社交短句优先于通用 QA；新增 `english/acoustic_intent.py`，60 个短 key phrase，只在 fallback 且非确认态时按 score>=-1.35、margin>=0.35 二次判定，命中 emit `acoustic_intent_rescue`。冻结 `transition-20261125/en-a1-035/`（544 项、`FROZEN_RUNTIME_035.json` SHA256 `79c1b1c18fbb8bb85abc532ef986eb7cd36372625b8775c6518b0696e3b21e6c`、`verify_runtime_035.py` SHA256 `7524EF04FA3839BA0F7CF86AE8AADD6C0623A017F1FF2523957924A0F7AE448A`）；`holiday_checks` 34 项全绿，`run.ps1 -Check` `passed=true`、`devices_opened=false`、912 条路由、035 五个 flags 全 true，最新报告 `english/reports/en-a1-035-567500194b0b49c9a8b0fb54fc5d9837/RESULT.json`。真实声学、20 轮/15 分钟、S3/实卡、儿童仍未验证；BGM 仍 81 首，100 首扩充因缺源文件/授权未执行，未用替代音频冒充。报告 `transition-20261125/en-a1-035/EN_A1_035_REPORT.md`。

**2026-11-24 00:4x 更新（EN-A1-029：命令闭集、仅故事监听、AEC 按采集时间配对）**：2026-11-23 真机 57abe93f 会话 28 条 bargein 转写中，Stop 仅 stop 3 次、Continue 仅 continu 1 次通过，Goodbye 6 次通过；失败集中在 stock/stopck、contiu/contenu/ctiiu、by bye/ba ba。独立复核进一步指出 028 的前缀匹配把 5 条普通句误判为命令（continue the song…、resume the music later、resumed yesterday、goodbye is only a word、see you tomorrow…），且 confirmation/fallback 回复也开了监听、AEC 两个不同采集时刻取到同一段最新参考。029 改为：命令只做 normalize 精确匹配 + 有限白名单 + 有界正则 `^cont[a-z]{1,5}u$`，彻底去掉 startswith；`stock` 保持 None，不收 `ba ba`；`_listen` 只在 `decision['action']=='story'` 时启停 voice monitor，confirmation/fallback 不监听；`DeviceSink.reference_snapshot_at(capture_time)` 按麦克风采集时间选择参考窗口，`_input` 给每块 PCM 带上 `captured_at`。冻结 `transition-20261121/en-a1-029/`（FROZEN_RUNTIME_029.json 543 项、verify_runtime_029.py、生成器、en_a1_029.patch 7,435 B）；`english/run.ps1` 改指 029。复验 `passed=true`、route_checks=912、freeze_sha256=2bf3cb64…8fb1、en_a1_029_command_exact/aec_capture_pairing/story_only_monitor 全 true、独立 probe 13 条命令正负例 0 失败、devices_opened=false。真实 AEC/阈值/误触发和 S3 仍未验证；029 只保证逻辑与闭集，不宣称声学通过。
**2026-11-23 12:0x 更新（EN-A1-028：真实转写变体、故事监听与命令原子性）**：869c072c 真机会话暴露三个问题：continue/bye bye 的 ASR 转写（containu/canu/cantanio/comiu/conani/canio、b bay/ba bay/to bye）不在 027 的精确命令表；voice 点播/节日确认后的故事由 _listen 直接播放，未接 _start_bargein；_voice_command 在 state_lock 外 pause/resume，切歌可让旧 Stop 暂停新曲。028 只加入真实出现过的有限变体白名单与 continue/continu/contine/resume、goodbye/byebye/seeyou 前缀（contain/country/can you 仍 None），故事播放 try/finally 启停监听，Stop/Continue 与 _voice_close 的共享 sink 操作全部收进 generation 同一临界区。冻结 transition-20261121/en-a1-028/（FROZEN_RUNTIME_028.json 543 项、verify_runtime_028.py、两个生成器、en_a1_028.patch 9,478 B）；run.ps1 改指 028。复验 passed=true、route_checks=912、freeze_sha256=6320dce8…84b5、en_a1_028_command_variants/story_monitor/command_atomicity 全 true、devices_opened=false。_stop_bargein 按 monitor 身份停止，旧 close 不再可能停掉新 generation 的监听。真实麦克风、AEC/阈值/误触发和 S3 仍未验证；continue/bye bye/故事 stop 需按复测卡重测。

**2026-11-22 12:0x 更新（EN-A1-027：A1b 受损节日词确认 + PC 语音打断原型）**：上一轮长句回归中 `tell me a chrestmas story` / `tell me a creasm my story` 因修复只看句尾而落入 unclear；027 将节日词修复改为全句 1/2/3 token 有界扫描，保留 4 字符门限，故事请求命中修复时先 `stories.asr_confirmation`，yes 后按 proposed holiday 选故事，`crema/crime/cross` 负例不误修。PC 端新增闭集 barge-in：`stop` 在当前 PCM 位置暂停、`continue` 原位恢复、`bye bye/goodbye` 关闭 talk+BGM 全部通道且不播 TTS 告别；`I am listening.` 仅是设备提示语。新增 `english/bargein.py`（PC-only，pyaec 可选降级），`DeviceSink` 增加 pause/resume/reference_snapshot，runtime 接线并在 story/music 前后启停 monitor；input_device/threshold 透传。冻结 `transition-20261121/en-a1-027/`（`FROZEN_RUNTIME_027.json` 543 项、`verify_runtime_027.py`、两个生成器、`en_a1_027.patch` 32,478 B）；`english/run.ps1:19-20` 改指 027。复验 `passed=true`、`route_checks=912`、`freeze_sha256=21e680dc…d908`、`en_a1_027_a1b_repair=true`、`en_a1_027_bargein=true`。未开麦克风/声卡/串口/烧录；真实 AEC/阈值/误触发仍需用户实测，S3 未改。

**2026-11-21 23:2x 更新（EN-A1-026：重复字母 hello 变体修复）**：23:15 电脑样品真实语音回归中 4 次 hello 有 2 次被 ASR 写成 `helllo`，因 `_GREETING_VARIANTS` 只覆盖 `hello|hallo|helo|...` 而落入 `fallback.unclear`；录音本身正常（1.86s、RMS −25.0 dBFS、峰值 12557、削波 0）。026 把该正则改为 `hel+o+|hallo|hulo|hullo|hellow|kalo|...`，仍只做整句 fullmatch，`hello there/help/hell/yellow` 不命中。新增 `transition-20261121/en-a1-026/`（`FROZEN_RUNTIME_026.json` 542 项、`verify_runtime_026.py`、两个生成器、`en_a1_026.patch` 1,682 B）；`english/run.ps1:19-20` 改指 026。复验 `passed=true`、`route_checks=904`、`freeze_sha256=4dc9978a…282f`、`en_a1_026_hello_variants=true`，025 的三个 flag 仍 true。未开麦克风/声卡/串口/烧录；真实语音复测待用户按同一张卡做 3 次 hello。

**2026-11-21 13:4x 更新（A2 OCSC 8000 步微调与 int8 结论）**：在优云智算 RTX4090 上完成 OCSC field 子集 8000 步微调（26,099 条/19.64h，CC BY-NC-SA 4.0 仅非商用研究）。field test 119 条整段 WER：float 31.9%（4000 步 37.0%，零样本 85.8%）；同权重 int8 **46.1%**；int4 GPTQ **63.4%**；现役旧 int4 86.9%。int8 文件 9,776,704 B，现有 `partitions.csv` 的 asr_model 10,223,616 B 可放入（余 446,912 B），**无需改分区**；int4 与 int8 同尺寸且多损失 17 分，不取。报告与 hash：`transition-20261120/gpu-rental/A2_OCSC_REPORT.md`；产物在 `transition-20261120/gpu-rental/download/`。下一步最高收益是 A1 受限语法/域内词表，然后 3.1 板实测 int8 的 RTF/内存/发热，再决定替换现役模型；int8 板端速度参考上游 2s≈498ms、4s≈675ms、10s≈1187ms，未实测前不宣称端侧通过。

**2026-11-20 11:5x 更新（EN-MATCH-022 受损数字与标题阈值）**：25 条真人录音重放显示 `stary w`/`story w`/`track aeion`/`track a tin` 的既有 rescue 全部不触发，根因是 ASR 丢字/坏词，文本层无法救；同批 `play honta canifuia` 对 M043 文本得分 .600，差 .02 未进确认。022 只做两件可验证的匹配层修复：①`media_names.catalog_number_repair()` 仅修 request head（`stary/starry/stori/trak`）和末尾 `to/too`→two，命中后只返回 `media.number_confirmation`，说 yes 才播；②标题确认阈值 `.62→.60`（margin 仍 .15），救回 M043。`story two` 仍直接播；`track a tin`/`sorry to` 仍不进确认。冻结 `transition-20261120/en-match-022/FROZEN_RUNTIME_022.json`（566 项，route_checks=860，passed=true，freeze_sha256=b7ea259e…1338）；19 项 unittest 全绿；45 条 fixture 18/23、播错 0，剩余 5 条均为 ASR 丢字，留待 A2 微调或 native 解码偏置。

---

## 10. 决策记录（已定，不再重议）

- 按键开对话，无唤醒词；长按 600ms（用户 2026-11-16 改，覆盖合同的 1000ms，保留历史记录）。
- 故事存文本、板端实时 TTS；BGM 存完整音频；不存整篇 PCM。
- 4GB 起步、兼容 8/16GB；1000 故事 + 240 BGM 为目标，不为容量造内容。
- 双节日共用一套资源；两包同 nano 音色。
- 首版不做通用问答；Hello Buddy 退出必过项。
