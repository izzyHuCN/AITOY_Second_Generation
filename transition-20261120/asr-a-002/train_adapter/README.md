# A2 BabyTalk 训练适配层

## 已生成
- field/segments/：按 OCSC STM 时间轴切好的 16 kHz 单声道 WAV，前后各 50 ms padding；文本已去 `&uh/&um/xxx/<...>` 等填充与标注。
- field/manifest.jsonl：BabyTalk `train/finetune.py` 需要的字段 `file/ref/split`；train 26,099 条 / 19.64 h，test 119 条 / 0.07 h（6/7/8/9 岁各约 30 条）。
- field/test_manifest.jsonl：119 条 test 的独立清单，便于自写评测。
- field/noise.jsonl：空文件；OCSC 没有可用的“纯噪声床”，训练时不会混入噪声。要加噪声，后续单独录/找 CC0 噪声床，不要把儿童语音当噪声。
- field/stats.json：条数、小时、年龄分布。

## 接到 BabyTalk
BabyTalk 的 `finetune.py` 把 `data/field` 写死为 `ROOT/data/field`。两种接法：

1. 本机测试（不复制 2 GB）：在 `english/vendor/babytalk-.../train/data` 下建 junction：
   `New-Item -ItemType Junction -Path "...\train\data\field" -Target "...\asr-a-002\train_adapter\field"`
2. 租 GPU 时：把 `field/` 整个目录上传到服务器 `train/data/field`。

同时需要 NVIDIA 底座：
- `train/data/models/citrinet_256_ls/stt_en_citrinet_256_ls.nemo`（HuggingFace `nvidia/stt_en_citrinet_256_ls`，9.8M 参数）
- `train/data/models/citrinet_256_ls/model_config.yaml` 与解包后的 `model_weights.ckpt`（`citrinet.py` 的 `unpack_nemo()` 会自动解包 .nemo，但 config 需要同目录）
- 我们**没有** 100 h LibriSpeech 和 TTS 清单；训练命令用 `--weights field=1.0` 只学 OCSC。代价是可能遗忘通用英语，需在 dev/test 上看是否过拟合；若效果不稳，再补 LibriSpeech-clean-100 或 TTS。

## 命令（GPU）
```bash
cd train
uv sync
uv run finetune.py --device cuda --steps 4000 --batch 24 --workers 8 \
  --weights field=1.0 --eval-every 500 --ckpt-every 500
```
- 上游在笔记本 GPU 上 4000 步约 15 分钟；4090 更快。先跑 500 步看 dev/test，不要盲跑满。
- CPU：`--device cpu` 可跑，但本机 i7-1355U/12 线程、16 GB RAM 估计 3–4 天；batch 要降到 8–12、workers 4，否者内存吃紧。
- 训练完 `model.pt` 在 `data/train/runs/<stamp>/`；用 `export/` 的 `export_onnx.py` → `int4_gptq.py` → `mmrt_export.py` 转 int4。

## 许可红线
OCSC 继承 CHILDES/TalkBank，CC BY-NC-SA 4.0，仅非商用研究；不得再分发、不得上传到会保留数据的云服务。租 GPU 时只传加密包、关闭快照、用完销毁实例；严格合规应使用本地 NVIDIA 机器。

## 未做
- 未安装 torch、未下载底座、未训练、未改现役模型。
