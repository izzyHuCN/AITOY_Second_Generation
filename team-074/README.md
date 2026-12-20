# 074.1 · 端侧英文玩偶研发交接

**阶段一未通过。** 当前硬件是 ESP32-S3。最新体验版从电脑一次装入模型与答库，板端做采音、识别、判断和播放。电脑仍需保持连接，控制开始、暂停和下一轮许可。轮流说话，无逐题提示输入或人工确认。范围限 [1,000 个英文问法](../team-043/bank.jsonl)，含 880 个首轮、120 个追问，61 个答组。

|要查什么|入口|
|---|---|
|实际听感、错答、等待时间、实验分母|[验收与失败案例](RESULTS.md) · [JSON 状态](STATUS.json)|
|001–074 做过哪些实验、什么被淘汰|[逐批复盘](HISTORY.md) · [043–044 旧交接](../team-043/README.md)|
|训练、解码、否定、板端时序|[技术路线](METHOD.md) · [实现范围](reference/README.md)|
|下一步谁可以帮什么忙|[075 协作问题](REVIEW.md)|
|输入脚本与评测材料|[50 题体验卡](cards/experience.md) · [同义表达与干扰](cards/transfer.csv) · [原千句内容源](../team-035/INDEX.md)|

首场用户估计约一半听懂。设备有 57 次播放回执，其中 34 次直接回答，23 次追问或要求重说。语义正确率未知。不能把 34/57 当准确率。历史四人回放的 734/800 是首选答组命中。换说法时，六种合成声音的正确放行从 240/264 降至 97/264。

## 三分钟复核

在 team-074 下运行，Python 3.10+、C++17。使用原仓库已有的千句文件，无需串口或云服务。

```sh
python -B verify.py
c++ -std=c++17 -O2 native/test.cpp -o check74
./check74
```

第一项检查摘要、关联数据、分母和汇总一致性。第二项覆盖 1,000 个题号、上下文约束、六种新增音频编号和原端点规则。可选用 NumPy 运行 `python -B research/test.py`，只使用人造信号和示例分数。上述自检不能复现实录或证明新读者表现。

**边界。** 本目录是公开代码与证据包。私人适配权重、校准参数、音频、逐条真人输出、设备身份、配置和可刷写镜像均未发布。实际测试应用与权重尺寸见 STATUS.json。不要直接把历史 F80000 文件当成 K+R 使用。

**Team / AI entry.** Start with STATUS.json and RESULTS.md. Stage one remains open. Separate the top answer group, eligibility, playback and human judgement. Test paraphrases and out-of-scope inputs independently. Report losses alongside gains. Never upload voice recordings or derived personal features.
