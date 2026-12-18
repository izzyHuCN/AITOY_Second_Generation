# 二代英文玩偶 · 研发交接 035

**2026-12-17，工程审查版。** 希望陌生人第一次拿到玩偶，说出原千句中的任一句就能得到可靠回应。产品完全离线。036 正在执行，F40000 专项、F60000、教师收益、芯片速度等结果均待验收。请从这里进入，仓库根目录旧记录按日期查阅。

## 十分钟开始

在本目录用常规 Python 3.10+ 执行，避免 -O 跳过断言。第一行仅需标准库，后两行需要 CPU PyTorch 和 NumPy。

```sh
python -B check.py
python -B check.py --smoke
python -B check.py your_16k_mono_pcm16.wav
```

第一步检查题库、说话人隔离和公开权重。第二步用零信号验证前向与 CTC 运算。第三步用自己的 0.1–10 秒 WAV 查看总 CTC 损失最小的三个问题。离线诊断穷举千句，库外输入也可能有候选，不含产品阈值、确认、TTS。请勿将个人 WAV 提交。

|你在做什么|先看|再看|
|---|---|---|
|理解产品和历史|[决策与路线](DECISIONS.md)|[产品总纲快照](history/product.md)、[历批索引](INDEX.md)|
|扩词和对话|[意图与出处](language/knowledge/sources.md)、[词频](language/knowledge/frequency.csv)|[千句](language/corpus/base.jsonl)、[扩展草稿](language/corpus/additions.csv)|
|训练、复算|[模型地图](history/033_总控验收/验收与模型地图.md)、[035 数据](history/035_总控验收/验收.md)|[公开训练包](research/032_总控验收/public33)、[专项回放](research/035/ZCode-A/train35_pub.py)|
|匹配、拒识|[粗排与精排](research/027_总控验收/screen27.py)、[文字与近音](research/035/Harness-D/web/core.js)|[候选门控实验](research/034_总控验收/gate.py)、[精排核对](research/035_总控验收/validate_exact.cpp)|
|板端|[推理内核](board/x1_model.cpp)、[固件实验](board/target/main/app_es035.cpp)|[音频链](board/acoustic_chain.cpp)、[重采样](research/035/ZCode-C/src)|
|并行开发|[当前八岗边界](history/035_总控验收/036_任务单.md)|本页下面的提交约定|

## 仓库与协作

本私库是工程主入口。根目录保留早期源码与历史，team-035 是增量审查快照。[英文协作库](https://github.com/izzyHuCN/AITOY_English_Engineering)用于内容与早期工程交流，不能据此推断当前模型。[旧 AITOY_NEW](https://github.com/izzyHuCN/AITOY_NEW) 是早期混合路线。[AITOY](https://github.com/izzyHuCN/AITOY) 和 [归档](https://github.com/izzyHuCN/aitoy-archive) 仅供历史追溯。中文离线、旧板参数与旧对话不覆盖当前决策。

- 先在 PR 写明子系统、输入版本、独占资源。以 main 新建独立分支，若依赖未合入的本快照则明确基线提交。一个改动一份 PR，提交复现命令、用例、改善和退化、耗时与回滚点。作者不自行合并。
- Harness-E 待命，后续负责与同事交换差异清单。原八岗继续 036。历史任务单只作证据，禁止按其中旧指令直接上云、写板或重跑。
- 本包保留历史源文件的相对布局和部分脱敏路径。<SG> 指二代根，D 指真人定向采集目录。研究脚本可能引用未随附的本地依赖、录音、缓存或工具，网页只收源码，板端未打包完整构建树。独立入口为 check.py。
- 不提交账号配置、个人音频、派生权重、逐条私人预测、未授权素材、聊天原文或封存集。开通成员权限前另核历史仓库访问范围。本次清单覆盖新增快照，不证明既有历史可向互联网公开。
