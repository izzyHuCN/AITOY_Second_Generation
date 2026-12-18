# Data scope / 数据与复现范围

- F80000.bin 是 043 实板使用的公开语料训练权重，二进制格式 X1W1、小端 FP32、14 个张量。F 系列沿用旧网络结构名称。权重不含优化器，不能直接续训。此处只分享公开基座，不包含私人适配、个人录音或逐段输出。
- [LibriSpeech ASR corpus, OpenSLR 12](https://www.openslr.org/12/) · Vassil Panayotov, Guoguo Chen, Daniel Povey, Sanjeev Khudanpur. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). 使用英语有声书分段、转录和筛选后的训练集，进行重采样、归一化、特征提取和模型训练。F80000 父训练清单 23551 段、256 个说话人编号，验证 440 段、39 个编号。040 新池 train-clean-360 中 11724 段、816 人进入公开训练包，1346 段、90 人留作开发。开发池经过筛选，不当作独立新用户。语料原文件不随本包分发。
- [Speech Commands v0.02](https://www.tensorflow.org/datasets/catalog/speech_commands)、[speechocean762](https://www.openslr.org/101/) 和 [VCTK](https://datashare.ed.ac.uk/handle/10283/3443) 只涉及历史对照或数据盘点，未包含其音频或混合训练产物。盘点有 17470 条公开语音、2393 个带来源前缀的编号，不能保证跨库身份唯一。公开多词短句 6667 条，按文本匹配未命中目标千句整句。已有目标原句 1062 条、902 种说法均来自一个人。人声数量与实际目标覆盖必须分开。
- bank.jsonl 是项目已公布的 [原千句](../team-035/language/corpus/base.jsonl)。text/ 中新增对照情境为本轮编写，使用虚构语境。录音计划不作为已有人声统计。请勿把评估场景当训练样本。
- 仅汇总研发记录。未随包提供私人音频、声纹、现场逐帧数据、私有模型、本机配置、设备身份、凭据或恢复镜像。没有这些受限材料时，可以复现代码自检和文本评分，可以自行授权采集做独立测试，不能复现所有历史原始波形实验。
