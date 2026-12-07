# AITOY 二代英文软件评审与工程归档

日期 2026-12-08。此分支以二代私有仓库主分支 `7d1d2a3` 为基础，补上 014 内容、板端候选、验证证据与软件评审材料。

## 先读这三处

- [项目介绍 PDF](reviews/20261208/software-technical-review.pdf) 包括项目现状、4 GB 存储预算、ASR 选型、对话与兜底、三方历程和协作任务。
- [产品总纲](PRODUCT_CONSTRAINTS.md) 和 [工程状态](STATUS.md) 记录既有需求与验收证据。12 月 8 日补充要求为节日、科普、情绪陪伴合计约 1,000 句起步。正文中的“验收测试句数”和“内容库存”分别统计。
- [新板记录](zcode-software-review-20261206/board-bringup-20261207/BRINGUP_REPORT.md) 的 ES8311 无应答按用户现场确认归于样机焊接。最新硬件工程见 [12 月 7 日设计](hardware-review/20261207/zuixinAI机芯_2026-12-07.epro2)。SHA-256 为 `33646f9c389465e69b5a1a3a40795cdd36517b3b97c5dfe3d3ea63c266bee96b`。

## 可研究的项目成果

| 内容 | 入口 | 已经有的证据 |
| --- | --- | --- |
| 电脑端参考 | [英文样机](english/README.md) | Python 控制、路由、媒体目录和真实 nano TTS 路径 |
| ESP32-S3 候选 | [混合 5500 固件](zcode-legacy-board/m31-full/harness/candidate-mixed-5500/) | C 源码、分区、构建入口和候选回执 |
| 识别对照 | [混合评测](zcode-software-review-20261206/ASR_MIXED_RESULT.md)、[独立保留集](transition-20261206/asr-overnight/heldout-eval/REPORT.md)、[旧板 A/B](zcode-command-20261206/asr-board-ab/comparison.md) | 区分主机回放、成人代读和新板启动 |
| 对话内容 | [通用 QA 叠加层](zcode-software-review-20261206/qa-expansion/common/qa/index.json)、[014 内容](production_library/user-test-014/) | 通用 63 主题／195 个问法、两节日各自的场景／小游戏／事实问答、23 个四轮对话组 |
| 容量和卡 | [容量核算与流式原型](transition-20261206/asr-overnight/capacity/README.md)、[新卡复制校验](zcode-software-review-20261206/board-bringup-20261207/CARD_COPY_VERIFY.json) | 新卡空卡约 3.74 GiB，写入 4,751 文件共 2,188,485,579 B。12 月 8 日读卡器实测空闲约 1.61 GiB，簇为 32 KiB，逐文件无差异 |
| 交接和历史 | [Harness 实板交接](HANDOFF_TO_CODEX_20261204.md)、[四线回执](transition-20261206/asr-overnight/FOUR_LINE_TRACKING_20261206.md)、[中文复用结论](transition-20261115/LESSONS_REUSED.md) | 中文 330 主题的历史线索，旧板 r6、旧 ASR、训练支线和验收边界 |

普通 Git 内容主要供软件评审。完整 014 卡、固件镜像、模型权重的可获得性以同库 Release 的资产清单为准。依赖和工具链按项目固定版本恢复。真人录音、原始聊天、凭据和实际配置遵循既有恢复边界；训练素材和第三方文本许可参见对应记录。

可直接转发的资料见[公开研发仓库](https://github.com/izzyHuCN/AITOY_English_Engineering)。公开仓库还提供实际语音和匹配算法、训练来源、电脑测试历史与当前硬件文件。

[实卡、模型与训练数据的 Release 下载和恢复](reviews/20261208/ARCHIVE_ASSET_INDEX.md)
