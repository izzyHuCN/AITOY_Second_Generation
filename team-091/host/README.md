# 091 · OV2 A 完整 Windows 推理包（测试）

**原厂未改动的原版 Oído V2A 声学模型 + 原版 LM + 1024 词元分词器，以及本项目 091 本机引擎。** 与 091 实板诊断使用的模型字节一致。本包用于同事开发联调/离线识别测试，不是成品固件，也不是已通过儿童验收的产品。

## 下载并运行

下载本目录（建议直接 Clone 或下载 GitHub 仓库 ZIP）。Windows x64，Python 3.10+ 64 位。无需第三方 Python 包。若系统提示缺运行时，需要安装微软 Visual C++ x64 Redistributable。三个完整文件都在 [models](models/)；DLL 在当前目录。

```powershell
cd team-091/host
py -3 run_wav.py sample.wav
```

其中 sample.wav 是你有权使用的 16 kHz、单声道、PCM16 WAV (最长 5.6 秒)。本程序不启动麦克风；同事的 PC 界面可把同格式 PCM 交给 `OV2A.infer_pcm(pcm_bytes)`，每进程只建一个实例、不并发，最后 `close()`。它使用 091 的 front90.dll / host83.dll 与前缀重启路径，输出原始英文 ctc、lm、声学前三候选 ids/scores 和 restart_count，不替代对话引擎的意图、确认、拒绝、回答逻辑。bank 为 [冻结 replay](../replay.csv)，请检查 [banks.json](../banks.json)。slots 不是普遍稳定 ID。

本次本机只读验证：复用 091 的既有公开 dev0 测试输入，包装层返回 ctc/LM、前三 ID 及整数分数与冻结记录逐项完全一致（15 帧）。未重新录音；未声称所有输入或另一台电脑即刻通过。

## 文件与来源

- [oido_v2a.tnm](models/oido_v2a.tnm), 7,705,504 bytes；[oido_v2.tlm](models/oido_v2.tlm), 1,288,852 bytes；[tokenizer.model](models/tokenizer.model), 260,411 bytes；SHA-256 见 [models/SHA256SUMS](models/SHA256SUMS)。原厂 Hugging Face 文件页的 SHA-256 与本地三个文件匹配。
- host83.dll、front90.dll 为本地 091 的原件；SHA-256 见 SHA256SUMS；对应源码保留原批次子目录，入口 [source/091/board](source/091/board/)，[build_host.cmd](build_host.cmd) 为移植的 MSVC 编译入口，须在 VS x64 Native Tools 命令提示符运行。新电脑重编尚未验证。GPLv3 源码及原厂声明见 [licenses](licenses/)；上游 Oído 源码 commit [c8d60325](https://github.com/lokutor-ai/oido/tree/c8d60325ba8bffd4bad65a9ac63c713ee64d1aae)。
- 不替换已验收的原权重，不上传衍生训练权重、训练声学特征或真人/儿童/用户录音。完整模型授权需以原厂条款与实际用途为准。
