# 硬件对接资料副本

2026-11-15：以下为2026-11-14来源核查的完整链接表，随英文Demo独立保存。最新进展：电脑端同源BabyTalk int4 ASR及sanoTTS en_us_e12nano已实际工作；尚未接板/烧录/验证TF。用户已说明旧板就是此前推荐的型号，历史ESP-Spot S3/N16R8/ES8311线索匹配；实物修订仍在接板前核对。电脑Demo不改变下列PCB/PCM/供电待核条件。

---

# 英文离线样品：ESP32-S3方案、证据与对接链接

核查日期：2026-11-14。当前目标是先做稳定、可验收的英文样品；不是继续中文扩库，也不是改成联网对话。年龄仍6—9岁。用户明确本轮以可行性测试为准，非商业模型许可不作为技术淘汰条件；原许可记录保留。本文件不代表整机已实测。

## 结论与首版取舍

**ESP32-S3 N16R8上已有英文开放词表ASR和完整文本TTS的代码及项目方实板证据，保留S3主控、TF存文本/索引的方向值得继续。首轮样品优先用BabyTalk的原生C/ESP-IDF组件做听说闭环；Oído v2＋Ito作为识别/音色对照。** 这是原型验证路线选择，不是对儿童效果或量产可用的承诺。

选择BabyTalk作第一条样品路线，是因为同项目已提供16kHz PCM→文本、英文文本→24kHz PCM的C接口、内存互斥与参考音频驱动，避免首轮同时组合两套未共同验证的引擎。它的噪声表现和nano音色都有局限；若现场达不到验收，转Oído/Ito对照，不靠扩充问答库遮住ASR错误。

拟定首版：麦克风→S3英文ASR→对话控制/有界检索→TF上的答案文本→S3英文TTS→音频Codec/功放/喇叭。无服务器、无手机、无局域网计算盒、无LLM生成要求。允许同一MCU听/说分时、先从按键发起录音验证，唤醒和抢话后续独立验。样品只放一小份可核对英文文本，先验闭环，不凑4GB。

## 方案表：均附原始链接

| 候选 | 已找到的实质证据 | 当前取舍 |
|---|---|---|
| **BabyTalk / Citrinet-256＋sanoTTS nano** | [项目](https://github.com/tlack/babytalk)、[原生C接口](https://github.com/tlack/babytalk/blob/25c9a73b1d54a48b649b781572ac37fdad761d80/components/README.md)、[基座模型](https://huggingface.co/nvidia/stt_en_citrinet_256_ls)；4-bit ASR实文件5,991,232B；TTS含发音字典约1.9MB；N16R8参考板录放音链路 | **首轮闭环基线**。仅英文、录完后转写；作者噪声测试错误率仍高，nano明显合成感；不能把干净朗读指标当儿童效果 |
| **Oído v2 A/B 英文ASR** | [源码/版本区别/限制](https://github.com/lokutor-ai/oido/blob/c8d60325ba8bffd4bad65a9ac63c713ee64d1aae/README.md)、[v2数据](https://github.com/lokutor-ai/oido/blob/c8d60325ba8bffd4bad65a9ac63c713ee64d1aae/results/v2/numbers.json)、[HF作者模型页](https://huggingface.co/lokutor-ai)；A=7,705,504B、B=5,931,424B，LM=1,288,852B，单核流式 | 主要ASR对照。项目方0.54/0.72实时因子来自定速送入录音，不是完整麦克风实测；默认还等0.8秒静音。不能把259/431ms说成孩子说完到玩偶出声总延迟 |
| **Ito 英文TTS** | [项目](https://github.com/lokutor-ai/ito)、[片上文本前端](https://github.com/lokutor-ai/ito/blob/d7c27659dbc5ace2f338b18e0db5fb88fd8ba838/esp32/FRONTEND.md)、[HF模型卡](https://huggingface.co/lokutor-ai/ito)；当前有英文文本→音素→PCM的片上路径 | 作为更大语音模型的对照。分享中“前端只能在电脑”已经过时；但最新大量时延/稳定性报告是无I2S的PCM计算测试，必须补真实喇叭播放。不能将其原三套权重分区直接与ASR拼接 |
| **lspr98 Conformer-STT-S3** | [原始实现与实板表](https://github.com/lspr98/conformer-stt-s3)、[基座](https://huggingface.co/nvidia/stt_en_conformer_ctc_small)；英文全文转写，代码/模型独立有据 | ASR备用参考。约14MB模型、原配置占用较大SRAM，4秒音频项目方约5秒推理；首样不优先 |
| **Ivy / esp_ai** | [完整项目](https://github.com/iamankushpandit/esp_ai)、[阶段内存预算](https://github.com/iamankushpandit/esp_ai/blob/35b2b77088a511a9fdaf3ee5f06ac7ed7bd069cc/docs/MEMORY_BUDGET.md)、[来源表](https://github.com/iamankushpandit/esp_ai/blob/35b2b77088a511a9fdaf3ee5f06ac7ed7bd069cc/THIRD_PARTY.md)；ES8311＋SD＋分阶段STT/TTS | 重点参考SD模型读取、释放/复用内存与Codec，不采用它的LLM、屏幕、网络校时或产品GPIO。其来源整体/子模块许可不能仅看一个README标题 |
| **Whistle-ESP32** | [S3独立C实现](https://github.com/andrisgauracs/whistle-esp32)、[原模型](https://huggingface.co/Cactus-Compute/whistle)；是开放转写，演示控制LED不代表只有固定命令 | 备用ASR；约14.5MB裁剪模型对16MB Flash紧，仍需另配TTS。不能把P4/32MB PSRAM项目当作S3已通过 |
| **PicoTTS** | [ESP-IDF组件](https://github.com/DiUS/esp-picotts)、[原Pico代码](https://github.com/DiUS/esp-picotts/tree/main/pico)；完整文本→16kHz PCM，英文US/UK，约1.1MB运行RAM | 低集成风险TTS备选，尤其旧板原16kHz录放音；音色必须试听，不承诺神经TTS自然度 |
| **sanoTTS** | [主项目](https://github.com/Ampixa/sanoTTS)、[S3端侧应用](https://github.com/Ampixa/sanoTTS/tree/master/mcu/ports/esp32s3)、[HF权重](https://huggingface.co/ampixa/sanoTTS) | 既是BabyTalk上游，也可单独做TTS对照。不同nano/heart/其他voice、Arduino/原生IDF前端和实测不是同一配置；大voice有P4限定，不全搬到S3 |
| **Leokani** | [Arduino库](https://github.com/Milliwatt-Labs/leokani-arduino)、[IDF版](https://github.com/Milliwatt-Labs/leokani-esp-idf)、[模型](https://huggingface.co/milliwattlabs/leokani-tts-7M) | TTS候选记录；README明确S3会有播放停顿，P4实时数据不移用到S3，不优先用于“先稳定样品” |

## 三个平台搜索的实际收获

- GitHub：重点核到上述实现的C接口、分区表、真实限制和参考板条件，33份文本源码/文档已在本目录sources原样留证；仓库树元数据锁定具体commit。
- Hugging Face：核查Oído模型卡、Ito模型卡、sanoTTS模型卡、NVIDIA基座、Cactus Whistle。HF搜索缓存/旧卡与GitHub当前分支对速度、版本和许可有差异；首样按明确commit/模型文件版本走，不能混用。
- Gitee：本轮定向检索尚未核到比上述原始实现更完整的S3英文端侧听说项目。[小智服务器示例](https://gitee.com/zouchuan/xiaozhi-esp32-server/blob/develop/README.md?skip_mobile=true)明确有Python/Docker服务与WebSocket；[另一个镜像](https://gitee.com/wenj91/xiaozhi-esp32-server/blob/main/README_en.md?skip_mobile=true)同类。它们可以研究通信/流程，不能算本产品纯MCU离线ASR/TTS证据。此结论仅限本轮检索，不宣称Gitee不存在其他实现。

## 现有两种板子必须分开

### 用户手里的旧板：优先实验载体

历史工程对应ESP-Spot S3，N16R8＋ES8311。参考[乐鑫介绍](https://docs.espressif.com/projects/esp-techpedia/en/latest/esp-friends/solution-introduction/ai/llm-solution.html#esp-spot)、[开源硬件](https://oshwhub.com/esp-college/esp-spot)。历史私有工程的README/config.h已只读核对，提取结果在old-spot-hardware-evidence.json；尚未识别当前实物、接串口或烧录。

历史S3分支：I2S WS17/BCLK16/DIN15/DOUT18，Codec I2C SDA2/SCL1、PA40，MCLK=NC，原录放音均16kHz。**不是新二代CI板的GPIO表。** BabyTalk的TTS输出24kHz，需要明确录放切换重配I2S/Codec，或正确重采样到16kHz；不能拿24kHz PCM按16kHz播放。需要核当前Codec驱动的时钟来源和板修订，不能照搬Waveshare ES7210引脚。

旧板是否有TF卡座/接出的可用SD引脚尚未确认。没有卡座时，可以先做语音子系统实验；最终TF文本检索必须接真实TF验证，Flash小库不冒充卡验收。接线/扩展方案由硬件根据实际旧板确认；不在本文件给未经实物核对的线序。

### 新二代设计：仍需音频前端适配

新版工程尚未焊板。S3为ESP32-S3-WROOM-1U-N16R8；模拟麦进CI1303，HPOUT经FM8002A推喇叭，S3当前只与CI接UART，没有已验证的原始PCM采集/播放接口。因此：

1. S3、TF座及文本库思路可以保留；**不能据软件可跑就直接删CI1303、认定其余PCB完全不用改。**
2. 若保留CI作音频桥，先让供应方提供同固件原始PCM输入输出、采样率/位宽、UART持续吞吐和流控证据。现有命令ID/文本TTS协议不等于PCM桥。
3. 若不保留CI，由硬件评估接到S3的数字麦/Codec与音频输出。功放、麦克风和静音控制如何复用，单独核连接与供电，不在此直接选定元件或改图。
4. 3.3V电源、SD读写、双核推理/功放脉冲负载和温升要验证。原CN3085电池/充电参数待核项仍有效；英文算法不改变充电问题。

## TF与资源怎么放

首样建议：ASR模型放S3可映射的内部Flash，固件含一份英文TTS数据；英文答案文本和索引放TF，按需读，不把GB库搬入RAM。不存逐答案音频，不上PC版BGE/PyTorch。语音模型热访问的读取路径不等于普通TF文件读取，不能仅修改路径就认为性能不变。[ESP-IDF I2S](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/i2s.html)

BabyTalk参考4-bit分区：4MiB app＋6MiB model，加启动/NVS后约10.06MiB，仍在16MiB以内；模型真实5,991,232B，6MiB模型槽可容纳。app还要实际链接确认，不能把这些算术当固件已编译。4GB/16GB总卡预算不变，但首样不靠填满容量来验收。

Oído＋Ito可研究单voice的自定义分区：8MiB ASR槽＋1.25MiB LM槽＋4MiB TTS槽＋2MiB app及启动区，静态总量15.3125MiB；前提是所选voice、合并app与各阶段峰值都实际符合。Ito原配置放三套候选权重，几乎占满整Flash，不能原样叠加。此方案未联合编译/上板，不作为首样放行依据。

## 对硬件部门的最短对接内容

> 我们先做英文离线样品，S3完成自然句ASR→TF文本检索→TTS。已有BabyTalk完整C听说链路及Oído/Ito备选，主控N16R8和TF方向先保留。现有ESP-Spot S3＋ES8311旧板先做录放音/语音验证。请确认旧板TF扩展条件，并评估新板让原始PCM进入/离开S3的最小改动：CI若只输出命令ID不能作ASR入口；保留它当Codec必须有PCM桥证据，否则调整音频前端。请同时核3.3V负载裕量及原充电参数。

## 证据等级与下一步

本轮完成源码/原始文档核查、对象哈希、Flash容量算术；未下载模型权重、未运行ASR/TTS推理、未编译固件、未接板/上电/录音/烧录。项目方实板与本项目当前实板分开标注。首台样品的步骤、检查口径和停止条件见《首台样品验证路线.md》。
