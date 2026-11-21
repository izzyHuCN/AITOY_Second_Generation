# 英文离线电脑 Demo

这是电脑上的真实 **BabyTalk C ASR → 英文控制/有界检索 → sanoTTS nano C 合成 → 声卡**。运行时不联网。当前没有 LLM；回答来自可审阅的 24 个问点或明确的控制/分享/算术分支。这不是 ESP32 已部署的证据。

## 直接启动

在 PowerShell 中运行（无需切换工作目录）：

```powershell
& 'C:\AITOY_NEW\Second_Generation\english\run.ps1'
```

对麦克风说 **Hello Buddy**，等它回答后提问。之后可以连续提问；20 秒没有输入回到待机。每句结束等待 1.2 秒静音，最长 8 秒；超长句明确丢弃，不使用截断转写。播放时关闭录音。**Esc 或空格取消并回到待机，Q 退出**；正在播报时应使用键盘停止，因为半双工不同时监听语音。说 `stop` / `goodbye` 也会在下一段录音识别后回到待机。

缺模型、DLL、文本或音频设备会明确报错，不更换引擎。默认不保存麦克风音频，也不保存真人转写。

查看设备或更换设备：

```powershell
& 'C:\AITOY_NEW\Second_Generation\english\run.ps1' -Devices
& 'C:\AITOY_NEW\Second_Generation\english\run.ps1' -InputDevice 2 -OutputDevice 5
```

设备号以现场列表为准。当前默认设备是 HECATE GM400 耳机/麦克风；默认 RMS 门槛为 450（16 位采样单位），可用 `-Threshold 200` 等调整。门槛太高会漏掉轻声，太低会把噪声当成输入；儿童/口音/室内噪声仍需实测。

## 真人 20 轮

真人测试尚未完成。需要留存本地转写、回答和耗时证据时，用户主动启动：

```powershell
& 'C:\AITOY_NEW\Second_Generation\english\run.ps1' -Log20Turns
```

日志追加写入 `output/live-user-turns.jsonl`，从启动就开始记录，不保存录音、不上传真人数据。记录启动/监听、每5秒采集统计、录音结束原因与时长/RMS/溢出、真实ASR转写、唤醒判断前后状态、决策、合成、播放、取消和异常；并附北京时间、会话ID、PID、事件序号。没有唤醒或没有播报的输入也有诊断证据，旧日志不会被清空。

自动脚本、预录音、合成音和文本注入均不计作真人 20 轮。请先说唤醒词，再逐句说自然英文，例如：

1. What is your name?
2. How are you?
3. What can you do?
4. Thank you.
5. I feel happy.
6. I am not sad.
7. I wish Dad would comfort me.
8. Say something to comfort my mom.
9. You are amazing.
10. I will visit the Moon.
11. What is the Sun?
12. What is the Moon?
13. Why is Mars red?
14. What planet do we live on?
15. Can penguins fly?
16. Are whales fish?
17. How many legs does a spider have?
18. Please calculate two times sixteen.
19. What is Jupiter?（应承认当前不知道）
20. Goodbye.（应停止对话，回待机）

这只是试用顺序，不是登记给 ASR 的命令词。还要观察轻声/停顿、实际听感、错对象/漏否定，以及播放中按 Esc 后是否仍有余音。日志数量不自动代表质量通过；`goodbye` 不播报，但其转写、状态和决策仍被记录。

2026-11-15首轮试用：用户主观反馈约一半准确；旧版只在完成播放后记日志，实际没有生成真人日志，因此不能计算WER或完成20轮验收。旧候选及首失败已封存在 `history/first-live-trial-20261115`。本次只修普通情绪时间修饰/Buddy称呼和事件可观测性，没有改模型、放宽唤醒或扩库。合成音回灌诊断中，真实模型把 `Hello Buddy` 转写为 `hulow body`，按现有规则不唤醒；这不是对真人识别率的估计，见 `reports/synthetic-native-wake-diagnostic-v2.json`。

## 已完成的验证

- 固定版本同源 C 特征提取、MMRT、CTC 和 int4 模型；真人预录 WAV 实际转写 `go forward ten meters`。
- 任意新句子实际通过 nano 规范化、gold 发音词典和神经合成；24 个库回答均完成真实合成。
- 72 种问法及控制、否定、引述、对象、愿望行动者、未来计划、未知拒识、完整单步算术检查。检查入口 `checks.py`，证据 `reports/check-evidence.json`。
- 默认声卡实际打开采集 0.5 秒（只留内存）、播放新合成句子、取消播放/采集后资源关闭；见 `reports/audio-device-probe.json`。这是设备通路证明，不是麦克风识别质量或用户听感验收。
- Python socket 连接被拒绝时，实际 WAV → ASR → 路由 → nano 仍工作；这是软件检查，不冒充操作系统防火墙或断网实板测试。
- 仅复制声明的运行文件到隔离子目录，以 Python `-I` 模式重新完成真实 WAV ASR、读库和 nano 合成；见 `reports/runtime-independence.json`。没有读取旧中文源码/环境。

**待完成：用户实际试听和真人连续 20 轮；儿童/噪声表现；ESP32 接板、TF 实卡、烧录、功耗及内存。**

## 引擎与文件身份

| 项目 | 固定身份 |
|---|---|
| BabyTalk | [25c9a73b1d54a48b649b781572ac37fdad761d80](https://github.com/tlack/babytalk/tree/25c9a73b1d54a48b649b781572ac37fdad761d80) |
| ASR | Citrinet-256 int4，5,991,232 字节，SHA-256 `bdb6be064984b86af7c7ead182b2852420edaae252733264cd76f81bad0f8d47` |
| sanoTTS | [18e26b2b365bff41d211e516b0760021451438f1](https://github.com/Ampixa/sanoTTS/tree/18e26b2b365bff41d211e516b0760021451438f1) |
| 音色 | **en_us_e12nano**，294,642 参数，24 kHz；不是网页 heartnano / en_us_e13b |
| TTS 权重 | 前端 175,456B + 解码器 164,224B；从实际 C 数组还原后核对哈希，见 `reports/model-verification.json` |
| 发音前端 | 上游 nano 英文规范化 + gold 词典；遇到 OOV/丢音素会显式失败，不偷偷漏词 |
| 宿主工具 | [LLVM-MinGW 20261104 官方版本](https://github.com/mstorsjo/llvm-mingw/releases/tag/20261104)，Windows UCRT x86_64，便携目录内使用 |
| 预录音 | [CMU PocketSphinx goforward.raw](https://github.com/cmusphinx/pocketsphinx/blob/master/test/data/goforward.raw)，仅添加 16kHz 单声道 WAV 头；来源与哈希见 `samples/SOURCE.json`，未使用其识别引擎 |

宿主适配仅负责内存、计时、模型文件和符号导出；ASR 计算/CTC 和 TTS 规范化/字典/合成来自固定 C 源码。nano 副本做了上游 `prepare.sh` 的单 scratch bank 和可设语速变更；不启用 heart、q4 声音或 MCU SIMD。原始 vendor 文件保持原样；`SOURCE_HASHES.json` 包含原文件与适配副本的哈希。

`tf-card` 是电脑上的逻辑目录：UTF-8 回答正文、answer_id、独立索引。读取时校验回答哈希；不宣称真实 TF 已通过。索引和文本由 `make_library.py` 可重建。

检索有阈值和相近候选差值，允许未知拒识；当前是保守的小库，未登记的改述可能拒识。有限情绪/分享/愿望分支只能处理明确结构，不是通用自然语言理解。算术仅 0–100 整数的单步运算，非整除会明确说明；不截取引述、否定、复合句内的算式。

## 独立重建与检查

所有本项目文件均在 `english` 内，不依赖旧中文源码、Harness venv 或旧训练目录。Python 基座仍是本机 Python 3.12；`.venv` 不应直接移机复制，移机须重建。

```powershell
& 'C:\AITOY_NEW\Second_Generation\english\setup.ps1' -Download
& 'C:\AITOY_NEW\Second_Generation\english\.venv\Scripts\python.exe' -B -X utf8 'C:\AITOY_NEW\Second_Generation\english\checks.py'
```

`setup.ps1` 联网安装固定 Python 小依赖；`-Download` 仅在准备阶段获取固定源码/便携编译器并验哈希。运行入口不调用安装或下载。换机器可传 `-BasePython '实际Python3.12路径'`。

只测真实 WAV，或用新文字真正合成并播放：

```powershell
$py = 'C:\AITOY_NEW\Second_Generation\english\.venv\Scripts\python.exe'
& $py -B -X utf8 'C:\AITOY_NEW\Second_Generation\english\demo.py' --wav 'C:\AITOY_NEW\Second_Generation\english\samples\goforward.wav'
& $py -B -X utf8 'C:\AITOY_NEW\Second_Generation\english\demo.py' --say 'A small green turtle is walking beside the lake today.' --play
```

`--text` 仅测试文本路由，不能称为 ASR 测试。阶段状态与失败记录在 `IMPLEMENTATION_STATUS.json`。所有硬件候选和原始链接见 `HARDWARE_LINKS.md`。

## 许可记录

ASR 模型由 NVIDIA Citrinet 权重转换量化，CC-BY-4.0，保留 NVIDIA 署名。BabyTalk MIT。nano 数据头标 MIT，词典来源 misaki / Apache-2.0；sanoTTS 整库 GPL-3.0，ESPHome 部分文件授权范围有歧义。上游 BabyTalk 建议带 TTS 分发二进制时按 GPL-3.0-or-later 处理，见 vendor 内 `components/sanotts/LICENSES.md` 与 sanoTTS LICENSE/NOTICE；保留全部上游文件，不把“本轮可技术测试”写成量产许可通过。
