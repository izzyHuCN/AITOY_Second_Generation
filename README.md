# AITOY · 二代英文离线玩偶

**最新工程交接（2026-12-23）**：[092 验收与 093 待验收](team-093/README.md) · [091 完整 OV2 A Windows 推理测试包](team-091/host/README.md) · [092 7000 组问答](team-092/content/combined.csv) · [093 8166 组候审问答](team-093/F/merged/combined.csv)

091 的原版 OV2 A 模型、原 LM、分词器与 Windows 推理 DLL 已补齐；092 保留检索优化及原版声学权重；093 九项研发交付均 ready，**仍待总控验收、实板/真人实测**。详见交接页。不要将模型候选就绪时间视为实际开口时间，或将候审题库视为已部署。

---


**[历史研发交接 · 081–091](team-091/README.md)** · [实板与离线结果](team-091/RESULTS.md) · [修订版 5000 组问答](team-091/revised.csv) · [315 组增量](team-091/additional.csv) · [对话引擎输入示例](team-091/adapter.py)

2026-12-21 · **阶段一仍在验证。** O V2 A 流式 ASR 提供原始英文、前三候选和整句声学分数。对话引擎负责语义和回答。请核对题表摘要，091 的实板对照表与本轮修订表有 40 个位置不同。TF 卡仍为 445 段旧测速回答。未验证 5000 组真实对话或陌生用户正确率。

|想做什么|入口|
|---|---|
|复核 076–080、运行离线检查|[080 交接与测试命令](team-080/README.md) · [诊断版本差异](team-080/RESULTS.md)|
|复核 075 三线进展|[输入处理、声学训练、语义和声学候选](team-075/README.md) · [下轮协作](team-075/NEXT.md)|
|复核 074 和未解决问题|[实板及回放](team-074/RESULTS.md) · [逐批复盘](team-074/HISTORY.md) · [协作任务](team-074/REVIEW.md)|
|历史 043 · 本机体验 F80000 的候选和确认逻辑|[离线桌面自测](team-043/README.md)|
|检查追问、否定、暂停和改述|[179 个英文情境](team-043/text/README.md)|
|历史 044 · 训练、识别与延迟|[进展和对照](team-043/RESULTS.md) · [协作清单](team-043/REVIEW.md)|
|查高频词、知识图谱与内容扩充|[035 内容交接](team-035/README.md) · [历史千句](team-043/bank.jsonl)|
|查历史任务与背景|[历史索引](team-035/INDEX.md) · [早期工程说明](team-043/HISTORY.md)|

新实验从最新 main 建短期分支，验证后发 PR。请仅提交可共享的代码和汇总，不要上传任何私人录音、设备信息、账号资料或私人训练产物。

历史快照仅供查阅与恢复，不要用旧配置覆盖当前工程。

- [2026-12-08 英文工程](https://github.com/izzyHuCN/AITOY_Second_Generation/tree/c4d6b64b88f5ea8ad3edc314ecbc33b76b32528e)
- [2026-12-16 数据归档](https://github.com/izzyHuCN/AITOY_Second_Generation/tree/231c6104ddd00a20fc9ea9c7cd0ca72f6340889c)

For collaborators or AI agents, begin with [team-091](team-091/README.md). Review the evidence and privacy scope before running experiments. Historical notes describe earlier builds.
