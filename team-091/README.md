# 二代英文玩偶 · 081 至 091 对接

**阶段一尚未验收。** ASR 侧负责采音、原始英文、声学前三候选及分数。对话侧决定语义、否定和改口、是否回答与如何回答。请先冻结题库版本，再开始联调。

[实验与限制](RESULTS.md) · [版本摘要](banks.json) · [5000 条修订问答](revised.csv) · [清理记录](changes.csv) · [相近意图复核](review.csv) · [板端和检索源码选段](src/)

**本机内容候审共 5315 组。** [315 条增量](additional.csv) 接在 revised.csv 后面，使用 ID 关联。增量仅用于内容开发，不参与 091.1 的 5000 题板测。[主库近义分析](retained_review.csv) · [增量 64 对复核](additional_review.csv)，其中 8 对建议优先人审。独立音频已在本机生成并校验，未上传或写卡。主库和增量均需事实、年龄适用性和试听复核。

## 同事可以直接做的工作

1. 用 Python 3.10 或更新版本运行 `python -B team-091/verify.py`。仅用标准库，不访问网络、串口、麦克风。运行时保留断言。SHA256SUMS 以本目录为准。
2. 在对话引擎里按问题 ID 加载 revised.csv。第一列 slot 从 1 开始，只有在对应版本的文件内有效。问题与答案均为候审文本。Pip 是占位名。新增的同义表达用于联调时请复用意图，避免把改述重复计数。
3. 用 [adapter.py](adapter.py) 解析 [fixtures.json](fixtures.json)。这是十个公开音频输入的电脑端解码参考，使用 **replay** 版本。对话引擎可以用自己的规则处理文本，需保留原始输出作复核。诊断题可能在目标库外，不能把排序第一解释为正确回答。
4. 做回归时分别报告原始词错误、词形归一化后命中、候选覆盖、最终直答、误答、拒答、对话引擎耗时及内存。两路为空、有候选但缺文本、否定翻转、口头改口、两种相近意图是优先负例。

## 版本与接口

| 输入 | 含义 |
|---|---|
| replay.csv | 090 冻结的 5000 组，091.1 第二套评分器用此顺序。src/rank91bank.h 仅读取声学词元 |
| revised.csv | 091 保留 4960 个 ID，另外 40 个位置改用新问题及独立回答。未烧录，不可直接套用 replay 的位置 |
| bank_sha256 | 对应 CSV 原始字节的 SHA-256，含换行。两端各自验证映射，摘要冲突时停止关联 |
| ctc_text / lm_text | 原始贪心、原版 LM 解码英文。均允许为空。文本缺失不得拼入题库句子冒充识别 |
| frames | 声学帧数。整次没有声音时另行发送无语音事件，禁止沿用上一轮 |
| ids / scores | 3 个一基位置与 3 个整型全句 CTC 分数，除以一百万后为自然对数似然。0 位置指空槽。下限饱和会标记 clamped。不可按百分比解读，亦不可跨句长直接比较 |

旧 2185 题 V 编号对应 445 个 TF 音频槽，与这两份表没有位置兼容性。语音侧不会根据同事的标准答案反向改写转写。当前只做了离线接口对照，尚未和同事的引擎合并上板。

## 代码和数据边界

src 中包含有效声段检测、起点重启、流式试算、候选评分和索引。live89.inc 与 stream_engine89.inc 是嵌入现有工程的源码片段，需要外部引擎和设备上下文。使用原 O V2 A 及配套 LM，上游权重、第三方训练录音、私人声音与转写、设备备份、凭据未包含。权重或固件的分发、商用另核授权。

**English handoff.** Use the revised table for dialogue development. Use the replay table only for the ten ASR fixtures. Bind each slot to its versioned ID and keep the raw transcripts. Scores are uncalibrated CTC sequence log likelihoods. The board experiment did not play replies. No independent user accuracy claim follows from it.

## 本机自测和训练方法

在本目录以 MSVC 开发者命令行执行 `cl /EHsc /std:c++17 /O2 /fp:strict check.cpp` 后运行 `check.exe`。程序对 5000 个题号逐个构造理想词元峰，并比较部分样本的无剪枝结果。只检查映射，不评估模型识别率。代码为桌面版，勿关闭断言。

[训练入口](training/fit.py) · [等预算矩阵](training/matrix.py) · [四组 CPU 冒烟](training/smoke.json)。这是代码审阅用摘录，运行依赖另行授权的上游引擎脚本、分词器、权重和本地派生特征。完整训练包不在公共仓库。原文件头默认分块 8，运行时显式选 16 和 64 帧左上下文。

[新增问答复核](additional_review.csv)含优先级。用 python -B verify.py 在本目录执行自检。
