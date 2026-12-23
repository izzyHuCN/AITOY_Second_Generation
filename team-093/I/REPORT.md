# 093 I 回执报告 · 7000 份音频与读卡验证材料

日期：2026-12-21（本机时钟）　角色：I　批次：093　阶段：仅主机离线，未接触任何硬件

## 0. 结论与状态

- 已完成：092 基线核验、7000 份 WAV 全量核验、`I/export/slots.csv` 映射、候选包 `I/export/A093.BIN`、10 槽样本包 `I/export/A093_SAMPLE.BIN`、包生成脚本 `pack93.py`、格式说明 `FORMAT.md`、主机 8 KiB 分块随机读取验证 `verify_pack.py`、27 项主机校验（26 负例 + 1 正对照）、`manifest.json`、整包/小样本包容量与传输时间估算 `capacity.json`、B 交叉核对脚本 `crosscheck_b.py`。
- 未完成项：B 的 `slots.csv` 尚未交付（093/B 目录不存在），因此 B×I 全量连接状态为 `pending_B_not_delivered`，错配清单 `b_mismatch.csv` 目前仅表头。按 093 转发入口约定“I 先交 7000 条映射，不等 B；若 I 已交付，B 与 I 交叉核对由 C 完成”，本回执按 **ready** 交付供 C 消费；B 到齐后可直接运行 `export/crosscheck_b.py` 生成全量连接与错配清单。
- 全程只在 `093/I/` 内写入；对 092、087 仅只读。未访问卡、串口、烧录、录音、外放、云资源；`087/voice/A087.BIN` 只做了 SHA-256 读取，仍为旧 445 段包，未改动。
- 新增 093 问答内容未混入；映射与音频完全来自 092 固定 7000 题基线。

## 1. 输入与基线核验（固定摘要）

| 输入 | 字节数 | SHA-256 | 结论 |
|---|---:|---|---|
| 092/content/combined.csv | 见 manifest | 1d7e0085039431d082d477d68aa0b524605e4354b9cc5f72306ba1b44961b206 | 匹配 092/voice/pack.json 与共用约定固定值；7000 行 |
| 092/voice/index.csv | 见 manifest | fbbbc2bfd8f70ba5102ead73b7885503a62c426c7ade9103affe991f4bc3ea6b | 匹配固定值；7000 行 |
| 092/voice/pack.json | 942 | 844059218cdc…（见 manifest 全值） | verified=7000、unique_pcm=7000、pcm_bytes=977090658、seconds=20356.055、sample_rate=24000、channels=1、bit_depth=16、deployed=false |
| 087/voice/A087.BIN | 77,886,464 | cb381fd170ac649537e4596f52f901e414b07e82c004d3f596377a95aa0e3c26 | 与 087/voice/pack.json 一致；旧 445 槽包，只读未改 |
| 087/voice/pack.json | 330 | 97d4ff42ea61… | sha256/slots=445/bytes=77886464 已核对 |
| 092/board/fw/main/card87.inc | 2215 | 0462d4b8e6af… | 旧读卡：/tf/A087.BIN、512 字节头、512 对齐、8 KiB DMA 块读、逐段 PCM SHA 校验 |

旧卡格式摘要（087/voice/pack.py + 092/board/fw/main/card87.inc + cache87.h）：512 字节头魔数 AI087PCM，后接 uint32 LE [445, 24000, size]，再跟两个 32 字节哈希；从偏移 512 起 445 段 int16 LE 单声道 24 kHz PCM，每段按 512 字节对齐并以 0 填充；`blockRead87` 以 8192 字节块读完整段后比对 PCM SHA-256 再放行。旧包 087/voice/pack.py 还对 raw PCM 做了首静音裁剪与 peak/samples 断言（1200<samples<240000、128<=peak<=19000）。

## 2. 分母与实测

### 2.1 7000 份 WAV 核验（build_slots.py 实测，耗时 55.15 s）

- 分母：092/voice/index.csv 7000 行 ↔ 092/content/combined.csv 7000 行 ↔ listen/*.wav 7000 个文件；实测通过 **7000/7000**。
- 每份波形检查：单声道、16 bit、24000 Hz、PCM（NONE）；`nframes == samples`；读取 PCM 长度 = samples*2；PCM SHA-256 == index.csv 的 sha256；合计与 pack.json 完全一致。
- ID/槽位：slot 严格 1..7000；id 唯一 7000/7000；answer_id 均为 `A-<id>` 且唯一 7000/7000；combined.csv 的 id/question/answer 与 index 一致；PCM 摘要去重后 **7000/7000 唯一**。
- 总量：总样本 488,545,329；净 PCM **977,090,658 字节**；总时长 **20,356.055375 s**（pack.json 记 20,356.055 s）；最短 26,206 samples（1.0919 s），最长 126,537 samples（5.2724 s，253,074 bytes）。
- 无重采样、无重编码、无静音裁剪：包内 PCM 即 092 WAV 的 PCM 字节，源/包 SHA-256、样本数与时长逐段相同（见 manifest.resample 与 verification.source_recheck）。
- `slots.csv`：列 `slot,id,answer_id,sha256,samples,wav_rel`，7000 行 + 表头；805,514 字节；SHA-256 `89578140c53cfbc409ae984a731962db4def4d4f93e96a26fde93716d2cc62e9`；wav_rel 相对 092/voice（`listen/<id>.wav`）。

### 2.2 候选包 A093.BIN（pack93.py 实测，耗时 44.37 s）

- 格式沿用旧卡音频布局并扩展：512 字节头魔数 AI093PCM + uint32 LE(slot_count=7000, sample_rate=24000, file_size) + SHA-256(slots.csv 字节) + SHA-256(entries.json 字节)，84..511 为零；其后 slot 1..7000 顺序的裸 PCM16 LE 单声道 24 kHz，每段 512 字节对齐、尾部补零；单段 SHA-256 只覆盖 PCM（不含头、WAV 头、填充）。详见 `FORMAT.md`。
- 文件 **979,177,472 字节** = 512 头 + 977,090,658 净 PCM + 2,086,302 填充；7000 槽；最长单段 253,074 bytes（< 旧包 max_clip_bytes 309,944）。
- 整包 SHA-256：`a6f5051bb6ad94045aede0a7fbb4d000f367786f02dcae1ddeed44ce0d8515fb`
- 头 512 字节 SHA-256：`bc54cb52ba443705e9977da6eac55cc51187fb7e44fd61fbb01677852496aea1`
- 头内哈希：slots.csv `89578140…`、entries.json `493942f79aca2d61318b1a388669ad79526f5968e789d9ac37f5808be13b37dc`（1,352,236 bytes，规范紧凑 JSON，含 offset/samples/bytes/peak/sha256）。
- 与旧固件兼容性：旧 092 固件写死 `/tf/A087.BIN`、`bytes87=77886464`、`header87`、`list87[445]`，**不能直接读 A093.BIN**；需 C 生成对应 cache93.h（list93[7000]、header93=bc54cb52…、bytes93=979177472）并改文件名/边界，或由 C 另行选择读取/分装方案。旧 A087.BIN 未动。

### 2.3 主机随机读取与负例（verify_pack.py 实测）

- 整包 A093.BIN：顺序 7000/7000 段全部通过；随机顺序 7000/7000 段全部通过（每段按 8 KiB 分块读并验 PCM SHA，种子 930093）；每轮 122,817 次块读，两轮共 245,634 次；本轮合计（含样本包与负例）主机耗时 2.413 s（文件已在本机缓存中，**不是**板端耗时）。
- 首末：首槽 slot 1（id Q00001，offset 512，51,480 samples，102,960 bytes，SHA 2b74be07…）通过；末槽 slot 7000（id S0921046，offset 979,027,456，74,904 samples，149,808 bytes，SHA 0390b53f…）通过。
- 跨块：7000/7000 段均跨至少一个 8 KiB 边界；仅 401/7000 段起点恰为 8192 对齐（首段 offset=512），读取方不能假设 8192 对齐。
- 填充与边界：全部 7000 段 padding 检查全零；头保留区全零；layout 校验无空洞/重叠、尾字节数吻合。
- 源比对：另抽 8 段（首、中、末 + 5 个固定种子随机）直接从 092 WAV 读 PCM 与包内比对，8/8 一致。
- 样本包 A093_SAMPLE.BIN（10 槽，原槽号 499/605/1337/1401/2331/2336/4025/5147/5434/5981，按 092 原槽号保留，仅主机示例）：顺序 10/10、随机 10/10 通过；1,419,776 字节（1,416,276 PCM + 2,988 填充 + 512 头）；SHA-256 `48aa46b614026aa67dd363a0472241f7dbfa682944ecd757c8243b697463e9e8`。
- 主机校验 **27/27 全部按预期通过**（26 项负例全部检出 + 1 项合法查表正对照；0 失败；样本包副本位于 I/tmp/negtest，未混入 export）：
  - 损坏：首段 PCM 翻 1 位、末段 PCM 翻 1 位、填充字节非零 → PCM sha 不符 / non-zero padding（3）
  - 包头：魔数错、size 字段错、slots 哈希错、entries 哈希错、按 087 魔数期望校验 093 包 → 均拒绝（5）
  - 缺失/空：包文件缺失、0 字节空文件、slots 缺一行 → 拒绝（3）
  - 截断/越界：截 1 字节（头大小不等）、末段 samples 放大越界、截断到末段中间、短读直接测试 → 拒绝（4）
  - ID 错位：entries 两项 id 对调与 slots 不一致、slots 重复 id、answer_id 改为 A-Q99999、slots 两行 sha 对调、slot 置 0、前两行槽序对调 → 拒绝（6）
  - 主机查表：slot 0/7001/-1/99999 越界拒绝、未知 id 拒绝、合法槽可查到（5 负例 + 1 正对照 = 6）
  - 合计 3+5+3+4+6+6 = 27；逐条名称、预期串与实际错误见 `export/verification.json` 的 negative 数组。

## 3. 产物清单（均在 I/export/；manifest.json 记录除自身外全部文件的 SHA-256/字节数）

| 文件 | 字节数 | SHA-256 |
|---|---:|---|
| A093.BIN（候选包） | 979,177,472 | a6f5051bb6ad94045aede0a7fbb4d000f367786f02dcae1ddeed44ce0d8515fb |
| A093_SAMPLE.BIN（10 槽样本包） | 1,419,776 | 48aa46b614026aa67dd363a0472241f7dbfa682944ecd757c8243b697463e9e8 |
| slots.csv（7000 映射） | 805,514 | 89578140c53cfbc409ae984a731962db4def4d4f93e96a26fde93716d2cc62e9 |
| entries.json（包内偏移/样本表） | 1,352,236 | 493942f79aca2d61318b1a388669ad79526f5968e789d9ac37f5808be13b37dc |
| entries.csv | 827,286 | 38748dbf131b90b0371360646bbf288c9ccdb61658ece8c8814ca1a005eb93a8 |
| sample_slots.csv | 1,182 | 820627755820b01e847a32f6c4c86ec431437a19f4a765c1b00ec4d9d32298d4 |
| sample_entries.json | 1,896 | 566ff2e73768e4342671ff99ea0ca5f3303655bc2a0020d435ef29eff6063fd8 |
| sample_entries.csv | 1,196 | 8cceade1b3c02db25fc1c2b5e5a72bdddc24ce0cba285ff05d84e286543702b6 |
| FORMAT.md（格式说明） | 8,265 | 000a88d8a939873634e2c75902ba9cf0079d012db8de62202dd1b5e8e9cc030e |
| verification.json | 9,544 | 485bb2ae1d8df1e4f0105354f98effb3a7224d56f71657a1c883cf47c8b14d17 |
| capacity.json | 2,424 | 57c546b96f4c44347689a4325be698b68543f03d02afd6a8f2f2ac909933c117 |
| b_crosscheck.json | 845 | 5cba1ca7b76a164189dbeb2e8cf294ef7f1da836a6120aa6e38a99e82b0b67ca |
| b_mismatch.csv（B 未到，仅表头） | 24 | 2a48c1b3eb570f76ef210fe0379d87113f1116306c4f27c90ffbdc59da06b7e4 |
| manifest.json | 17,921 | 8fb3c664d3ba673afac1c3485dee137b0e6652312cb16dbef10dd97676369139 |
| build_slots.py | 4,773 | 8e60a080640114017143303dabe994c2d20db785fdf0dff2025773d37599ab9c |
| pack93.py | 7,581 | 7534768d64db3529646ea34e517a8b291002d9d8ccf208f1763610fd2894ad59 |
| verify_pack.py | 23,416 | b44cb3bbd3d2445fc7bc0914e7d8f2e6874537d17d27541794a45f2c9c97003d |
| estimate.py | 4,745 | 81b4874e2972e6913dff96b02d507291559827bcaafb5e02a881b4cdf6cf2333 |
| crosscheck_b.py | 4,868 | 73b49ed9e95fa7c7ea689e3e491532f72437e4bf6b9060818a11e0350c254b27 |
| manifest.py | 10,149 | 83e875a3665533bacde434d926215a6b130ad05f188d3c189a05acc26b6f83ec |

回执 `DONE.json` 由 `093/派发/receipt.py I ready` 生成，覆盖本 REPORT.md 与 export 下全部文件。

## 4. 容量与传输估算（字节精确，时间为估算）

- 整包：979,177,472 字节（979.177 MB / 933.816 MiB）；512 B 块 1,912,456 个；8 KiB 块 119,529 个；净 PCM 977,090,658 + 填充 2,086,302 + 头 512。
- 小样本包：1,419,776 字节（1.42 MB / 1.354 MiB）；10 槽；净 PCM 1,416,276 + 填充 2,988 + 头 512。任意子集可用 `estimate.py --slots 1,2,...` 精确算字节。
- CH340 2,000,000 baud 8N1 理论下限（10 bit/字节，不含分块协议/ACK/重试）：整包 **4895.89 s ≈ 81.60 min**；小样本包 **7.10 s**。087.4 实测 77,886,464 B 曾以该串口分块写入（原文未记耗时），实际会更久。
- 读卡器假设速率（十进制 MB/s）→ 整包：1→979.18 s；2→489.59 s；5→195.84 s；10→97.92 s；20→48.96 s；30→32.64 s；小样本包：1.42 / 0.71 / 0.284 / 0.142 / 0.071 / 0.047 s。
- 仅线性外推：087.4 整包读回校验实测 38.031 s / 77,886,464 B（≈2.048 MB/s），按字节放大整包约 478.1 s（8.0 min）；未在 7000 槽实测，槽数增加与寻址会改变耗时。

## 5. 复核命令（在 D0=真人定向采集 目录，本机 Python 3.12）

本机 `python` 不在 PATH，实际解释器：`<USER_HOME>/AppData/Local/Programs/Python/Python312/python.exe`（Python 3.12.10）；Node v24.19.0。

```
& "<USER_HOME>/AppData/Local/Programs/Python/Python312/python.exe" -B 093/I/export/build_slots.py   # 重验 7000 WAV 并重写 slots.csv（约 55 s）
& "<USER_HOME>/AppData/Local/Programs/Python/Python312/python.exe" -B 093/I/export/pack93.py         # 重建 A093.BIN/A093_SAMPLE.BIN 与 entries（约 44 s）
& "<USER_HOME>/AppData/Local/Programs/Python/Python312/python.exe" -B 093/I/export/verify_pack.py   # 主机顺序+随机读全部 7000 段、样本包、27 项主机校验（26 负例 + 1 正对照），写 verification.json
& "<USER_HOME>/AppData/Local/Programs/Python/Python312/python.exe" -B 093/I/export/estimate.py      # 写 capacity.json
& "<USER_HOME>/AppData/Local/Programs/Python/Python312/python.exe" -B 093/I/export/crosscheck_b.py   # B 到齐后连接并写错配清单；未到齐记 pending
& "<USER_HOME>/AppData/Local/Programs/Python/Python312/python.exe" -B 093/I/export/manifest.py      # 重算 manifest.json
& "<USER_HOME>/AppData/Local/Programs/Python/Python312/python.exe" -B 093/派发/receipt.py check      # 复核九份回执哈希状态
```

注：重跑 pack93.py 会重写 export 内 A093.BIN/entries 等文件，随后需重跑 verify_pack/estimate/crosscheck_b/manifest，再按复核修订要求重新生成回执；本次交付后不再改动。

## 6. 未测项、失败与限制

- 未做/未测：实板读卡与播放、TF 卡读写、串口传输、冷启动打开耗时、实卡带宽、板端内存峰值、7000 题全库检索集成、人工听审/适龄审核/体验验收。所有验证仅为主机侧；数字不代表儿童体验或实板通过。
- B 依赖：093/B 目录不存在，B×I 全量连接未执行（pending）；当前无错配数据可判断，不虚构“0 错配”。已提供 `crosscheck_b.py` 与 `b_mismatch.csv` 表头；B 交付后按 093 转发入口由 C 或后续授权运行。
- 与旧固件的差异：A093.BIN 为 7000 槽、979 MB、魔数 AI093PCM；旧固件写死 A087.BIN 的路径/大小/头哈希/445 槽表，不能直接读取。087 旧包做过首静音裁剪，093 未裁剪（保持 092 基线原样），音量/前导静音听感可能不同。
- 失败记录：开发中首轮负例 `id_misaligned_slots` 因断言落点在 row 0 的 entries/slots id 不一致而非“重复 id”，已把该负例改为改第 2 行 id 以命中 duplicate 检查并重跑，27/27 通过；无产品代码/数据失败。
- 传输估算未含协议分块头/ACK/文件系统/挂载开销；不是实测耗时。

## 7. 资源与下一步

- 资源：export 内 A093.BIN 约 933.8 MiB、其余产物约 4.6 MiB；I/tmp 下有 pack_summary/build_slots_summary 与 negtest 副本（约几十 MB，不参与回执哈希）。构建/验证均为单进程 Python，按段流式读写（最大单段 253,074 bytes；哈希流 1 MiB 缓冲），无额外依赖（仅 Python 标准库）。耗时：build_slots 55.15 s、pack93 44.37 s、verify_pack 2.413 s（缓存命中）、estimate/crosscheck/manifest 数秒。
- 下一步（C）：先读 `093/I/export/FORMAT.md` 与 `manifest.json`，复验 I 回执哈希；按格式选择/生成 cache93.h 或主机分装方案，把 7000 槽映射与 B 的 slots.csv 做全量连接（可运行 `crosscheck_b.py`），再由总控在另行授权的实板阶段验证实卡读取与播放。
- 需保持：不覆盖 `087/voice/A087.BIN`；不在未授权的真实设备上写入 A093.BIN；新增 093 问答不混入本包。
