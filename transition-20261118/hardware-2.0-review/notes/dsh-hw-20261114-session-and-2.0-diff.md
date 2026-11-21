# 2026-11-14 会话（Type-C 充电、存储卡与语音芯片选型）→ AI机芯_2.0 对照

> 作者：dsh-hw（子会话）。阅读对象：主会话 / hardware-2.0-review。
> 只读作业：未开音频设备、串口、烧录，未修改任何产品文件；本文件是唯一写入。
> 材料：临时提取目录 `aitoy_handover_20261118/dsh-e7729e13`（users.md 4 条用户消息、assistant.md 4 条摘要，时间 2026-11-14 01:41–02:57）；仓库 `hardware-review/20261114/`、`20261114-followup/`、`20261114-rev2/`、`20261114-options-codex3/`；`transition-20261118/hardware-2.0-review/epro2/` 的 `AI机芯.epru`（4,265,049 B）及同批分析生成的 `analysis/netlist-by-component.tsv`、`netlist-by-net.tsv`。**2.0 工程没有 BOM xlsx，阻值/型号无法从本目录读全，凡涉及具体参数均标“待 BOM”。**

---

## 1. 阶段时间线（硬件线，日期+动作）

| 日期 | 做了什么 | 依据 |
|---|---|---|
| 2026-11-04 | 按用户硬件清单评估离线语音+检索：S3 唯一处理器“无法确认承载完整链路”，建议先用 Linux 核心板；算出 16k/16bit/mono=32 kB/s，而 115200 UART 仅 11.52 kB/s，不能默认 UART 传连续音频。 | `hardware-review/20261104/硬件与离线软件适配评估.md` |
| 2026-11-08 | 定“时间/计算/离线播报”约束：**S3 内部 RTC 掉电即丢，不得据“芯片有 RTC”认定拔电池后仍知时间**；状态统一为“电脑参考验证／端侧待适配”。 | `hardware-review/20261108/时间计算与离线播报迁移约束.md` |
| 2026-11-10 | 需求 v1.0 冻结“CI1303 全文 ASR → 独立检索 MCU → 16GB TF → 端侧 TTS”，首轮目标 P50≤2s／P95≤3s、停止→静音≤300ms（目标，非实测）。 | `hardware-review/20261110/二代玩偶硬件功能需求说明.md` |
| 2026-11-14 01:41–02:51 | **本会话**：解释 `二代_AI机芯_2026-11-14.epro2`＋BOM xlsx＋STEP；提出 Type-C 既要给电池充电又要给全板供电，产品用“三节 7 号/5 号串联”；问 TF 选卡与逐步测试；问 CI1303 多音色/中英、U3 是否语音芯片、能否去掉 CI、按键改触摸、摇晃。 | 本会话 users.md |
| 2026-11-14 01:58–02:57 | 助手 4 条答复：板 39.97×39.97×1.60 mm、122 器件；CN3085 充电疑点（ISET 8.2Ω、R35 4.7MΩ、LDO 250mA vs S3 峰值 355mA）；Type-C 仅 VBUS/GND/CC、D+/D− 未接；TF 选卡与 Phase0–8 测试；CI 不能输出完整自然句文本→建议保留 CI 或换 Linux，去 CI 需改板加 Codec/ADC；触摸需改板、摇晃无 IMU。 | 本会话 assistant.md |
| 2026-11-14 15:44 | rev2 工程（786,604 B，SHA 407fd04b…）仅把 C12 从 100µF/16V 插件换成 100µF/10V 贴片；122 实例与网络名不变；**CN3085/R35/R46/R47 充电疑点未修**；另告碱性电池不得充电，Type-C 必须硬件防倒灌。 | `hardware-review/20261114-rev2/新版与碱性电池核查.md` |
| 2026-11-14 晚 | 硬件部门反馈：CI1303“应该不能输出完整文本”，可预存约 500 条离线命令；CI+S3“应该”能轮流识别/TTS（未演示）。判定为**输入能力缺口**，加 TF/扩库补不了。 | `hardware-review/20261114-rev2/硬件反馈_ASR入口缺口.md` |
| 2026-11-14 晚 | 英文 S3 端侧核查（BabyTalk/Oído/Ito/Conformer/Whistle/PicoTTS/sanoTTS 等）：找到 S3 N16R8 开放词表 ASR＋全文 TTS 的代码与实板证据，**收回“必须 Linux”，保留 S3 主控+TF 文本/索引**。 | `english/HARDWARE_LINKS.md` |
| 2026-11-15 | EN-HOLIDAY-001 替代通用问答；给硬件要求：S3 取真实麦克风 PCM 16kHz/16bit/mono、nano 出 24kHz/16bit/mono；整机独立电源＋Music/Talk 两路键；TF 最低 4GB FAT32 兼容 8/16；旧 ESP-Spot 引脚不可套。 | `transition-20261115/holiday-v1/HARDWARE_REQUIREMENTS.md` |
| 2026-11-16 | 《二代硬件对接说明》V1.0：**内置不可拆卸电池、Type-C 唯一充电；旧三节 AA/AAA 与旧 CN3085 全部不再继承；电池化学/串数/容量未定**；长故事存文本＋板端实时 TTS，BGM 存完整压缩音频；RTF≤0.5、停止≤150ms；Flash 参考 4MiB app＋6MiB model；录音窗 8s。 | `transition-20261116/hardware-content-003/二代硬件对接说明.md`、`PRODUCT_REQUIREMENTS.json` |
| 2026-11-18 | 出现 AI机芯_2.0 归档（`epro2/AI机芯.epru`）。网表粗清点：**移除 CI1303、CN3085**，改为 S3 直连 ES8311 Codec＋TP4056（1S 锂电）＋5V boost＋3.3V buck。同日软件侧千篇正文备齐、EN-ASR-014，但用户报真人识别“约十句成功一句”，硬件板仍未验证。 | 2.0 epro2/netlist；`STATUS.md`、`HANDOVER.md` |

---

## 2. 本会话的 11-14 版硬件分析结论（当时基线，均针对 CI1303 板）

**规模与架构**：板约 39.97×39.97×1.60 mm，122 个器件实例，无屏幕/触摸/IMU/电机/RTC/电量计。
链路：MIC1 → CI1303（ASR+TTS+Codec）→ HPOUT → FM8002A → 喇叭；ESP32-S3-WROOM-1U-N16R8（16MB Flash＋8MB Octal PSRAM）经 SDIO 4-bit 接 TF；CI UART1(PA2/PA3) ↔ S3 GPIO18/17；KEY1–6=GPIO4/5/6/7/8/39；电源键 GPIO15、自锁 GPIO16、电池采样 GPIO1、USB 检测 GPIO38、灯带 GPIO47、LED1 GPIO48；SD CLK/CMD/D0–D3=12/11/13/14/21/10，CD=9。

**充电/电池（当时主要问题）**：
- U8＝CN3085（**NiMH 充电管理**）；R44/R45=26.1k/10k，分压约 4.35V（3×1.45V）。
- R46/R47 各 8.2Ω 并联 4.1Ω，按 I≈1.218V/R_ISET 得 297 A 级数值 → 单位/选值错误；若为 8.2kΩ 并联≈297mA。R35=4.7MΩ 超手册 20k–1MΩ。
- 1A 线性充电 5V→3.6V 约 1.4W，不适合密封玩偶长时间充电。
- 电源拓扑：电池→Q1 AO3415→VIN→U5 ME2188A50PG 升 5V→U4 ME6209A33 LDO 3.3V；USB VBUS 经 D4 SS14F 并入 5V；H1.1 经 D6 可外灌 5V。**3.3V LDO 标 250mA，而 S3 峰值约 355mA，P0 余量风险**。Q1 自锁无保持电容，电池供电按 SW1 复位可能掉电。

**Type-C**：只接 VBUS/GND/CC（5.1k 下拉），D+/D− 未接、GPIO19/20 空 → **只能充电，不能枚举/下载/升级**；下载靠 H2（S3 UART0 6P），CI 另有 H1 4P，线序不同。

**功放/音频**：功放 SHUTDOWN 默认由 R42 10k 上拉关断，CI AIN2→R33/Q2 控制；**S3 无独立静音线**。FM8002A 增益 22k/4.7k≈4.7 倍（13.4dB），8Ω 约 1.5W。

**TF 选卡结论**：microSDHC 16/32GB Class10 U1 A1，FAT32/MBR/32KB 簇；h2testw 验卡、guiformat/Rufus 格式化；不要 64GB+（SDXC/exFAT）。测试分 Phase0–8；验收 P50≤2s、P95≤3s、停止≤300ms、卡错误不崩不自动格式化。

**语音芯片问答（当时的判断）**：
- CI1303 可定制多发音人，但一颗固件一个发音人；官方离线 TTS 为 GB2312、单次≤4K 字节、单发音人、10 级音量/语速/语调；英文仅常用单位，整句英文/中英混合未证；TTS 例程 UART1 115200、需 license（SDK 例程接收≤3000 字节，与 4K 方案不可混）。
- U3 是 FM8002A 功放，不是语音芯片、不能删。
- “去掉 CI 只留 S3”：当时判自然语言链路 S3 扛不住（BGE 约 96.4MB、Zipformer 约 25.7MB vs 8MB PSRAM），建议保留 CI1303 或换 Linux；**去 CI 必须改板加 Codec/ADC**。
- 触摸需改板（100nF 去抖致命、KEY6 GPIO39 非触摸通道）；摇晃不支持（BOM 无 IMU，一代 BMI220 未继承）。

---

## 3. hardware-review/20261114* 的结论与“已改/未改”核对

当时文档明确 **“接口/功能评审，不是电路签字或实板通过”**（`board-profile.observed.json`：status=draft_engineering_alignment_not_design_or_board_approval，hardware_tested=false；asr_full_transcription_proven=false；asr_tts_runtime_time_division_proven=false；charging_design_approved=false）。风险分级：P0＝CN3085 电池匹配、ISET、3.3V 余量、CI 自然句全文 ASR＋同固件 ASR/TTS 分时；P1＝Type-C 无数据、5V 三路汇流、功放默认关断、5V 灯带电平；P2＝无 RTC/IMU/屏幕/触摸、PA4 终端、XIN/XOUT 悬空、SD SI、天线。

对 2.0 工程逐项对照（网表证据见第 4 节）：

| 当时问题 | 2.0 现状（工程/网表） | 判定 |
|---|---|---|
| P0 CN3085 适配 NiMH、ISET 8.2Ω、R35 4.7MΩ | CN3085 实例已不存在；新增 TP4056（U4，ESOP-8，1 脚 NTC、2 脚 PROG→R12、3 脚 GND、4/8 脚 VCC/CE、5 脚 VBAT、6/7 脚经 R5/R6 驱动 LED2/LED3） | **已换方案**；新充电电流/温度保护参数待 BOM |
| P0 3.3V LDO 250mA vs S3 峰值 | 3V3 改由 U16（SOT-23-5）＋L1（3.0 mm 电感）同步降压从 5V 产生；R53/R54 分压到 FB | **拓扑已改**；额定电流/设定值待 BOM |
| P0 CI 自然句全文 ASR＋同固件 ASR/TTS 分时 | CI1303 已不在 2.0；S3 经 ES8311 自采自播 | **硬件入口缺口被绕开**；风险转为 S3 算力/RTF（见第 6 节） |
| P1 Type-C 无数据 | 2.0 仍只接 VBUS/GND/CC（R48/R49 下拉），D+/D− 焊盘空；下载走 H2 6P UART0（3V3/GND/TXD/RXD/EN/BOOT） | **保留，且与 11-16 需求“充电口≠USB 数据口”一致** |
| P1 5V 三路汇流/防倒灌 | VBUS→R7(1206)→TP4056；VBUS→D4(SS14F)→5V；VBAT→Q1→VIN→L2→U5 boost→5V；D1 从 5V 给灯带接口 | **仍无 power-path**；boost 无 EN/负载断开，充电同时是否电池放电/倒灌需实测（见风险） |
| P1 功放默认关断、S3 无静音 | 仍 R42 上拉 5V 默认关断；新增 PA_EN（U1.10）经 R4→Q2 拉低 SHDN；功放 U3＝FM8002A，5V 供电 | **已改善**：S3 可独立静音，满足“停止≤150ms”前提 |
| P1 5V 灯带电平 | 保留 3P 接口 U15（5V 经 D1、数据经 R43 从 U1.24），未见 WS2812B 实例 | **电平问题仍在**（3.3V 数据驱 5V 灯珠需实测/电平转换） |
| P2 无 RTC/IMU/屏幕/触摸 | 2.0 仍无 RTC、无 IMU（SC7A20HTR 仅在库）、无屏、无触摸 | **未改**；日期/摇晃/触摸需求若成立需改板 |
| P2 天线/PA4 等 | 用 WROOM-1U（外接天线座）；未见 PA4 相关器件 | 待硬件复核 |

---

## 4. AI机芯_2.0 工程实测（网表粗清点）

来源：`hardware-2.0-review/epro2/AI机芯.epru`（4,265,049 B，JSON-lines）与 `analysis/netlist-by-*.tsv`（同批分析生成；PCB 放置 110 个器件）。**2.0 目录内无 BOM xlsx**，因此只有拓扑、没有阻值/容值/型号。

**主控与存储**
- U1＝ESP32-S3-WROOM-1U-N16R8（16MB Flash／8MB Octal PSRAM），与 11-16 文档“16MiB 模组、4MiB app＋6MiB model”一致。
- TF：CARD1＝TF-SMD_TF-PUSH，4-bit（CLK/CMD/D0–D3 经 R20–R24 串阻，R14–R19 上拉 3V3），CD→U1.17，卡供电 3V3。
- 空闲引脚：U1 的 11/13/14/15/16/26/28/29/30/35 未接（约 10 个），可扩展但触摸/IMU 仍需评估通道与地址。

**音频链路（S3 全时负责 ASR/TTS）**
- MIC1（MIC-4013）→ R3 从 3V3 偏置 → C11 耦合 → ES8311 MICP_L（U2.18）。
- ES8311（U2，WQFN-20）：I2S_BCLK/WS/DIN/DOUT/MCLK ↔ S3；ES_I2C_SCL/SDA ↔ S3；3V3 供电。
- ES8311 模拟输出（U2.12）→ C28 耦合 → R30 → 功放 U3.4；U3＝FM8002A（5V，1 脚 SHDN 经 R42 上拉 5V、Q2 受 PA_EN 控制）；U3.5/U3.8 → 2P 1.25 喇叭接口 U8。
- **无独立 ASR/TTS 芯片、无第二颗 Codec**；麦克风为单模拟麦，无硬件 AEC/降噪。

**电源/充电**
- Type-C：USB1 仅 VBUS/GND/CC（R48/R49 到 GND），D+/D− 空；D5（SOD-123FL）为 VBUS 端 TVS。
- 充电：VBUS→R7（1206）→U4 TP4056 VCC/CE；PROG→R12→GND；TEMP 由 R8（自 VCC）/R9 与电池包 NTC（U6.3）分压；STATUS 经 R5/R6 驱动 LED2/LED3。
- 电池：U6＝3P 1.25 接口（VBAT/GND/NTC）→ **1S 锂电（4.2V）**，非三节 AA/AAA；Q1（P-MOS，AO3415/AO3416 之一）作 VBAT→VIN 开关，R10 上拉、U7＋IO16 保持、SW2＋D2 开机。
- 5V：VIN→L2（4.0 mm）→U5（SOT-89-3，库内型号 ME2188A50PG）boost；VBUS→D4（SS14F）并入 5V；C12 100µF/10V 在 5V。
- 3.3V：5V→U16（SOT-23-5）＋L1（3.0 mm）→3V3；反馈 R52/R53/R54。
- 按键：SW2＝电源（IO15 唤醒，D3 隔离；IO16 自锁保持），SW1＝复位（EN，R2/C4），SW3＝BOOT；KEY1/KEY2 经 U9/U10 两个 2P 接口引出 → 成品“Music/Talk”键需外接或另贴。
- 指示：LED1 经 R36 受 U1.25（“FG”）控制；LED2/LED3 为充电状态；另有 U15 3P 5V 灯带接口（数据经 R43 自 U1.24）。
- 移除项：CI1303、CN3085、ME6209A33 LDO、屏幕/触摸/IMU/电机均无实例。

---

## 5. 软件关键事实与数字（判断 2.0 是否够用的基线，2026-11-16～18 文档）

- 形态：完全离线英文节日故事玩偶，面向美国 6–9 岁；圣诞＋万圣共用主控/引擎/普通故事音乐；故事存 UTF-8 文本＋审校自然句分段/索引，板端真实 nano TTS；BGM 存完整压缩音频；**半双工**；按键长按 0.6 秒启动；20 秒静默只清上下文。
- 规模：61 篇故事、20,730 段、名义 18.95 小时真实 nano 逐段预检（非实播）；81 首 BGM 已入库；运行卡总计 1,039,892,208 B（音乐 1,023,696,258 B、故事 14,989,588 B）。目标扩到 1000 篇故事＋240 首 BGM（新增 939 篇候选，BGM 还差 159 首）。
- 资源：Citrinet int4 模型 **5,991,232 B**；Flash 参考 **4MiB app＋6MiB model**；PCM 池 **3×256KiB＝768KiB**；录音窗口 **8s×16kHz×2B＝256,000 B**；共享 arena 84,464 B；nano 输出 **24kHz/16bit/mono＝48,000 B/s**；ASR 输入 **16kHz/16bit/mono**；音乐源 44.1/48kHz 立体声需解码下混。
- 目标：实板平均 **RTF≤0.5**（含读文/G2P/推理/转换），停止≤**150ms**；旧需求目标 P50≤2s／P95≤3s（11-10）。
- 完成度：电脑端故事/BGM 播放链、真实 nano TTS 已通；**S3 固件、实卡、儿童/听审、ASR 均未通过**。用户 2026-11-18 反馈：真人识别约十句成功一句；EN-ASR-014 保守确认策略离线有效但**未部署**。
- 容量口径：TF 最低 4GB，兼容 8/16GB；按现均值 1000 故事＋240 BGM 约 3.280GB，4GB 预算 3.35GB，不为容量造内容。

---

## 6. 未解决问题与风险（按严重度）

1. **S3 单芯片承担全链路**：ASR（Citrinet int4 5.99MB）＋nano TTS（24k）＋TF 文本/索引＋BGM 解码＋768KiB PCM 池＋UI/路由，全部在 16MB Flash/8MB PSRAM 上。11-14 曾判 S3 跑 BGE/Zipformer 不够；英文小模型不同，但 **RTF≤0.5、P50≤2s、停止≤150ms 均未在 2.0 实板测**。CI1303 移除后，ASR 能力不再是“硬件缺口”，但变成“算力/实时性风险”。
2. **2.0 没有 BOM 值**：TP4056 PROG（R12）→充电电流未知；NTC 分压（R8/R9）与电池包 NTC 参数未知；3.3V 设定与额定（R52/R53/R54、U16 型号）未知；boost 限流/效率、功放增益（R30/R31）未知；喇叭功率/阻抗未定。**打样前必须拿到 2.0 BOM 逐项核对。**
3. **电池方案与用户 11-14 表述冲突**：用户当时说“三节 7 号/5 号串联”，2.0 改为 1S 锂电＋TP4056。11-16 文档已把“化学/串数/容量”列为未定并明确旧 CN3085 不继承，因此 1S 锂电是合理默认，但**需用户/硬件确认**（涉及安全、运输、认证、不可拆卸维修）。1S 锂电必须带保护板（PCM），否则 TP4056 无过放保护。
4. **无 power-path、boost 无 EN**：充电时 VBUS 5V 与 boost 输出并接；boost 无使能/负载断开，电池可能经电感-二极管向 5V 灌流或反向，实际行为需实测。11-14 的 P1“5V 三路汇流”未真正解决。
5. **无 RTC／无电量计**：S3 内部 RTC 掉电丢；2.0 无 RTC/纽扣电池。若节日内容依赖真实日期，离线设备无法可靠判断（11-08 文档已警告）；BAT_SENSE 仅电压分压，续航/低电提示精度有限。**需确认软件是否依赖日期**；若依赖，须改板或改用“用户选节日”的产品策略。
6. **触摸/摇晃/灯效仍不支持**：无触摸 IC、无 IMU；U15 灯带接口仍在但 3.3V 数据驱 5V 灯珠存在 VIH 风险，且未见灯珠型号。
7. **Type-C 无数据**：符合“充电口≠数据口”，但工厂升级/日志/恢复全部依赖 H2 6P UART0＋BOOT/EN 键；成品若封壳，需保留可维护测试点/内部排针，并确认 H2 是 2.54 排针的装配可行性。
8. **复位/自锁交互**：2.0 用 IO16 保持供电；若固件未及时拉高，松手即断电；深睡/关机策略、SW1 复位时是否掉电需实测（v1.0 曾有此问题）。
9. **热与安全**：TP4056 线性充电在密封玩偶内温升未知；1A 时约 0.8W、500mA 约 0.4W；需腔内热测试与充电曲线验证。
10. **ASR 体验**：单模拟麦、无 AEC；半双工可避开回声，但儿童近场识别率目前仅“约十句成功一句”（电脑端），实板未测，属最高产品风险之一。

---

## 7. 与硬件采购/打样直接相关的结论

**可以推进的部分**
- 2.0 的**拓扑方向正确**：S3（16MB/8MB）＋ES8311（ADC/DAC/I2S/I2C）＋FM8002A（PA_EN 可控）＋TP4056（1S 锂电＋NTC）＋5V boost＋3.3V buck＋4-bit TF＋卡检测＋H2 调试口。它同时满足 11-16 文档的“S3 取 16k PCM、S3 出任意 PCM、Codec/功放型号与静音、TF 连续小块读＋插卡检测、充电口≠数据口、保留下载/日志/恢复入口”。
- 相对 11-14 版，**CI1303 入口缺口、CN3085 充电疑点、3.3V LDO 余量、功放无 S3 静音**这四项在拓扑上已被处理；这是 2.0 相对 1.0 的实质进步。
- Flash 容量与 11-16 的 4MiB app＋6MiB model 规划一致；8MB PSRAM 能容纳 5.99MB 模型（放 Flash/映射）＋768KiB PCM 池，但余量需实测。

**打样/采购前必须落实（否则不能签字）**
1. 拿到 2.0 BOM：TP4056 PROG 阻值（目标充电电流，建议先 500mA）、电池包容量与保护板、NTC 10k/B 值、3.3V buck 型号/额定（≥500mA，按乐鑫建议留余量）、boost 型号/限流、功放增益电阻、喇叭 8Ω/1.5W 规格、LED 型号。
2. 1S 锂电＋不可拆卸：确认电芯认证、保护板、运输 SoC、充电温升与腔内热设计；确认用户接受“1S 锂电”取代“三节 AA/AAA”。
3. 充电与供电同时存在时的电流路径实测（是否电池放电/倒灌），必要时加 power-path 或理想二极管；boost 增加 EN 或选带真关断的型号。
4. 3.3V 上电时序、IO16 自锁保持、SW1 复位掉电、深睡/关机行为在首板逐项实测。
5. H2 6P 在生产/封壳后的可维护性；是否需要测试点或内部排针。
6. 若产品需要日期/触摸/摇晃/灯效：现在就要决定改板（RTC 或联网校时方案、触摸通道与去抖、I2C IMU 地址、5V 灯带电平转换），否则 2.0 不具备这些能力。
7. 首板验证顺序建议：电源/充电（含温升）→ 3V3 余量与 S3 峰值 → ES8311 录放音与 PA_EN 静音时延 → TF 4-bit 连续读＋插卡/拔卡 → S3 跑 Citrinet int4＋nano TTS 的 RTF/内存 → 长播 15 分钟/1 小时稳定 → 儿童近场识别率。

**一句话结论**：AI机芯_2.0 在拓扑上已经把 11-14 版最致命的“CI 无全文 ASR、CN3085 充镍氢、LDO 余量不足、功放无 S3 静音”换成 S3＋ES8311＋TP4056＋buck 的可行骨架，方向可打样；但**具体参数（BOM）、1S 锂电与用户原“三节干电池”的冲突、无 power-path、无 RTC、以及 S3 全链路 RTF 未测**这五项必须在首板/采购冻结前闭环，否则只能算“工程对齐”，不能算硬件方案通过。

---

## 8. 引用文件

- 会话：`C:\\Users\\26922\\AppData\\Local\\Temp\\aitoy_handover_20261118\\dsh-e7729e13\\{users,timeline,assistant}.md`
- 11-14 评审：`hardware-review/20261114/硬件软件颗粒度对齐.md`、`board-profile.observed.json`、`electrical-review-points.json`；`hardware-review/20261114-followup/补充核查.md`、`给硬件部门的简短确认.md`；`hardware-review/20261114-rev2/新版与碱性电池核查.md`、`硬件反馈_ASR入口缺口.md`
- 需求：`transition-20261115/holiday-v1/HARDWARE_REQUIREMENTS.md`；`transition-20261116/hardware-content-003/二代硬件对接说明.md`、`PRODUCT_REQUIREMENTS.json`
- 2.0 工程：`transition-20261118/hardware-2.0-review/epro2/AI机芯.epru`、`project2.json`、`analysis/netlist-by-component.tsv`、`analysis/netlist-by-net.tsv`
- 软件状态：`STATUS.md`、`HANDOVER.md`、`transition-20261118/en-asr-014/识别实验结论.md`、`english/HARDWARE_LINKS.md`
