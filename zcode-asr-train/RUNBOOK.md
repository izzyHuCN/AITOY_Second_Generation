# 收到 Codex 启动信号后的执行手册（待命，不执行）

前提：`scripts/gate_check.py` 返回 0；`INSTANCE.json` 由 Codex 写入；只使用
新实例的专属目录。旧关闭 SSH 端点不得复用。

## 0. 门禁与预算

1. 读 `GATE_DECISION.json`，确认 `allowed=true`。
2. 记录实例 ID、费率、余额、开表时间、独立硬截止；上传/安装/回收都计入
   3 小时和 6.45 元。
3. 确认 test 封存；104/136 独立 heldout 不参与训练、校准、checkpoint 选择。
4. 不用测试集选权重/量化参数；不使用无标注本机录音。

## 1. 环境（先在镜像内验证，不替换 CUDA torch）

```bash
python -c 'import torch; print(torch.__version__, torch.cuda.is_available(), torch.version.cuda)'
python -m pip install --dry-run ...   # 先看依赖
# 安装时加 constraints，保留镜像 torch；安装后再次验证 torch.cuda
```

`bootstrap.sh` 当前无约束；执行前必须加 `constraints.txt` 或 `--no-deps`
逐项安装，防止 CUDA torch 被替换。

## 2. 上传与校验

- 只上传 `code-upload.tar.gz` 与切分后的音频包；不上传 test/local-only。
- 解包后逐文件 SHA 对照 `SOURCE_MANIFEST`/`AUDIO_TRANSFER`。
- `verify_inputs.py` 改为流式 SHA，避免 `read_bytes()` 峰值。
- 先跑 `inspect_mmrt.py`/模型检查：257 输出、输入 exponent、wfmt；不要按
  文件名推断 int4/CB4。

## 3. 500 步冒烟

```bash
# 仅在新实例；最多 500 步
timeout ... python -u train/finetune_mixed.py --steps 500 --batch ... --device cuda
```

检查（`scripts/check_smoke500.py`）：

- loss 有限、无 NaN/Inf；
- 实际 step=500；
- 吞吐（samples/s）>0，显存记录；
- child/adult dev 分别记录，且没有 test；
- OOV/重复 CTC 目标已计数/过滤；`zero_infinity` 不掩盖不可对齐样本；
- 若失败，停止，不进入 4000 步。

## 4. 继续/停止

- 只有 500 步通过、预算/余额仍满足，才继续混合训练（初始 0.7 儿童/0.3 成人
  作为实验起点，不是结论）。
- 每 500 步 dev 选 checkpoint；test 只在最终一次评估。
- 超过 3h/6.45 元或 Codex 停表，立即停止；先下载结果再销毁临时盘。

## 5. 导出检查

- float：保存 checkpoint SHA、dev/test 分离结果、词表 257。
- int8：真实量化+校准，报告 bytes、input exponent、wfmt、CB4 是否实际
  packing；旧 9.78MB 研究导出不冒充 6MiB 可烧模型。
- 6MiB 分区：>6,291,456 B 必须标 research-only，不写板。
- 回收：下载模型/配置/日志/SHA；核对后 Codex 关机；Zcode 不自行停实例。

## 6. 验收边界

主机 WER/float/int8 一致不等于实板通过；旧 8000 int8 目前超出 6 MiB，且无
flash receipt。实板结论必须由 Codex/用户按真实 PCM、串口、板端日志另行记录。
