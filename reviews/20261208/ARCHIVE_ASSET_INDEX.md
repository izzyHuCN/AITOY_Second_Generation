# 英文实卡、模型与训练资产

## 完整 014 实卡

- [014 卡和候选固件 Release](https://github.com/izzyHuCN/AITOY_Second_Generation/releases/tag/english-014-engineering-20261208)
- [读卡器校验回执](card-reader-verification.json) 已核对实际卡上的 4,751 个文件，2,188,485,579 字节，和卡包每个文件的 SHA-256 一致。FAT32 簇大小 32 KiB，实测空闲约 1.61 GiB。
- 从 Release 下载 `ASSETS-MANIFEST.json`、`VOLUME-01-RECOVERY.json`、01 的五个分卷及 02–05 的独立 ZIP。按恢复 JSON 给出的顺序把 01 的分卷做二进制拼接，并用其中整档 SHA-256 校验。再将 01–05 一同解到独立空目录。完整卡从 `production_library/user-test-014/` 恢复。模型、应用与分区仍按对应实验镜像和回执配对。

## 模型、训练与历史界面

- [ASR 训练、权重、固件和电脑运行历史 Release](https://github.com/izzyHuCN/AITOY_Second_Generation/releases/tag/english-asr-training-20261208)
- 保存 8000 步和 5500 步检查点、项目已保全的 MMRT 量化模型和对照、Nano 与 heartnano 实际模型文件、原始 NVIDIA Citrinet-256 基座、电脑 DLL、历史界面、候选固件、LibriSpeech 成人训练及开发子集。每个 ZIP 实际解压逐文件核对 SHA-256，上传后对比 GitHub 返回的资产 SHA-256。
- [公开技术出处](https://github.com/izzyHuCN/AITOY_English_Engineering/blob/main/docs/technology-sources.md) 包含固定依赖版本、官方数据源和训练恢复入口。OCSC 原始儿童录音按 [TalkBank 重分发规则](https://talkbank.org/0share/rules.html) 从 [官方数据页](https://talkbank.org/childes/access/Eng-NA/OCSC.html) 获取。部分早期检查点仅在已关机的云实例中有记录，本地未见副本。

