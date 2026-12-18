# 英文玩偶研发交接 · 036–044

**2026-12-18 更新。** 二代 ESP32-S3 离线千句对话。当前板上是 043，使用公开训练的 F80000。044 仅完成离线实验。用户反馈能正常听到回答，等候仍过长。第一阶段尚未通过。当前主线是 1000 种说法、61 个回答组，另有扩展草稿，不要合在一起报覆盖率。

**Team entry.** Start with [open questions](REVIEW.md), [machine-readable status](STATUS.json) and [results](RESULTS.md). The shipped research fixture uses public F80000, a 32-candidate decoder and explicit confirmation. Batch 044 is offline only. A correct first hypothesis does not imply an offer, user confirmation or successful playback. The four-speaker cohort has been used repeatedly.

## 五分钟复核 / Quick start

从此目录执行，Python 3.10 及以上。前三条只需标准库。最后两条需要 clang++ 或 g++，可将 CXX 设置为编译器可执行文件路径。无需网络、麦克风或开发板。不会录音、调用云服务、自动播答或刷写。请只用获得许可的本地文件。

```sh
python -B verify.py
python -B text/reproduce.py
python -B text/context_trial.py
python -B demo.py
python -B demo.py your_16k_mono_pcm16.wav
```

- [demo.py](demo.py) 运行 C++ 声学模型、P7、Q8 初排、Q12 精排、043 分差与同答保护。自检使用合成噪声，预期 V0968、V0698、V0450，静音拦截。输入为小端 16 kHz 单声道 16 位 PCM WAV，0.1–10 秒。输出前三句、原规则是否提议及 043 处置建议。仅做离线诊断，未实现产品完整交互。输出序号从 1 开始，板端内部从 0 开始。
- [text/](text/README.md) 独立检查文本路由。只把 inputs.csv 送进预测端，cases.csv 只用于评分。179 条为新写的测试场景，已由编写方复核，未独立盲验。上下文试验属于看过失败后的探索。
- [复核问题与提交格式](REVIEW.md) 给同事及 AI 助手。请先复现基线，再做单变量改动。只需读取 main。并行开发从最新 main 拉取短期分支，结果走 PR。
- [结果与口径](RESULTS.md) · [数据来源](SOURCES.md) · [原千句](bank.jsonl) · [高频词和扩充方法](../team-035/README.md) · [原 035 资料](../team-035/INDEX.md)。

## 文件边界

|路径|用途|
|---|---|
|native/ + F80000.bin|可构建的桌面验证代码。meter44 是独立候选，未接管 demo 或板端|
|data/|按集合汇总、四轮去身份时延、公开实验指标。禁止把反复使用的回归集当新人盲测|
|text/|可复现实验和纯文本输入。未接入实板|
|reference/esp32s3/|043 实测集成代码摘录。缺少完整 IDF 工程、音频资产和现场配置，仅用于审查|
|research/|分批源码快照，保留原实验的模块关系供审阅。部分依赖旧目录、开发机数据或训练环境，不能直接整包重训|

请勿上传录音、原始会话、设备与云端标识、真实配置、凭据、含私有数据的权重或逐人声学特征。Keep personal audio, private checkpoints, device identifiers and credentials out of GitHub.
