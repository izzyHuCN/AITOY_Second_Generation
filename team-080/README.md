# 076–080 · 英文离线玩偶研发交接

**阶段一仍在验证。** 截至 080，ESP32-S3 上最近完成逐题实播的对话版为 **074.1**。同一位读者两组 40 题，严格答对 27、错答 1、澄清或重说 12。首选答组命中 34 次。33 道题此前用过这位读者的同题训练录音，成绩不能代表陌生用户。当前实验板上暂留 080.1 诊断版，尚待恢复 074.1。080 本轮有效现场录音为零，080.2 仅完成编译和主机模拟。

**English handoff.** The last scored playback run used 074.1 on an ESP32-S3. One returning reader got 27 correct answers in 40 turns. Seven more turns ranked the intended answer first but did not play it directly. No independent new-speaker estimate is available. The 080.1 diagnostic session ended without any captures. The 080.2 receiver timing comparison has only run on the host. No candidate has been promoted.

|需求|入口|
|---|---|
|厘清实播、放行、首选、目标词检出与延迟|[结果与分母](RESULTS.md) · [JSON 进度](STATUS.json)|
|接手硬件采音、声学训练或语义保护|[待办与验收设计](NEXT.md)|
|查看千问与原方案|[1000 个问法](../team-043/bank.jsonl) · [074 路线](../team-074/METHOD.md) · [075 试验](../team-075/README.md)|
|复核开发实验|[汇总 CSV](metrics/) · [摘要清单](SHA256SUMS) · [校验程序](verify.py)|
|审查接收时序|[074 对话](../team-074/reference/live63.inc) · [079 诊断](src/079/board/ab79.inc) · [080.1](src/080/board/ab80.inc) · [080.2 候选](src/080/warm/ab80.inc)|
|审查声学与保护|[增强和训练步骤](asr/domain80.py) · [区间对齐](src/079/semantic/align79.cpp) · [削顶统计](src/080/semantic/clip80.h) · [静默试验](src/080/control/idle80.hpp)|

## 在仓库根目录自测

以下命令均不访问设备、网络或真人录音。第一项只依赖 Python 3.10 及以上标准库。第二项需要 NumPy 和 CPU PyTorch，复用仓库里 075 的模型结构与损失函数。两项 C++ 测试使用 C++17，保持断言开启。

```sh
python -B team-080/verify.py
python -B team-080/asr/smoke.py
c++ -O2 -std=c++17 team-080/frontend/check.cpp -o front080
./front080
c++ -O2 -std=c++17 -DSTATIONARY80 team-080/check.cpp -o guard080
./guard080
```

Windows 下可用 clang++，输出名加 .exe。测试分别核对文件、统计一致性、合成输入梯度、分块采音、取消、双头对齐和保护分支。通过测试仅说明这些检查可复现。设备测时和识别率需要另行实测。

## 公开范围

这份交接沿用 074–075 的公开范围。frontend 是可独立测试的 076.1 版本。src 收录 077–080 的关键实现片段，保留实验编号，部分文件依赖 ESP-IDF、既有固件类型和未公开的权重或表。asr 提供增广和单臂更新内核，训练数据装配及文件写出留在本机。没有提供可直接烧写的包。CSV 只含群组统计或模拟输入，部分表有重叠切片，不能跨行求和。未上传真人音频、特征、单人明细、模型权重、备份、设备身份、凭据或原始会话。
