# zcode-asr-train：ASR 训练候选待命

日期：2026-12-06。状态：**STANDBY_NO_GPU**。本会话只审核现存部署包与
数据清单、准备待命脚本；未创建 GPU、未训练、未上传、未开串口/COM、未写 TF。

## 当前主线

旧 Harness 8000 步模型在旧板测试仍是主线。旧 8000 int8 保留为当前实板验证
对象与主机对照；但本审计发现它与 6 MiB ASR 分区不兼容，见
`AUDIT_MODELS.json`。**不得宣称实板通过。**

## 快速结论

| 项 | 结果 |
| --- | --- |
| 代码包 `code-upload.tar.gz` | 68 文件，4,106,408 B，SHA/元数据匹配 |
| 音频包 `audio-upload.tar.gz` | 2,501,965,701 B，SHA 匹配，gzip OK，31,857 条目 |
| 音频包含 test/local | 0 / 0 |
| OCSC train | 26,099 句 / 63 说话人 / 2,263,595,274 B / 19.639 h |
| 新 Libri 数据 | 1519+1089 句；解包 479,301,954 B；含压缩包 938,302,609 B |
| 新数据上限 | 1,000,000,000 B；余量 61,697,391 B |
| 旧 8000 int8 | 9,776,704 B，SHA `9816D267...`，**超出 6 MiB 3,485,248 B** |
| 旧 float | `model_8000.pt` 39,562,823 B，SHA `7CF0869C...` |
| 当前 5.99 MB 板端模型 | 6 MiB 内，CB4 wfmt=1，输入 exponent -5 |
| GPU gate | **BLOCKED**：无 GATE_SIGNAL/INSTANCE |

## 文件

| 路径 | 作用 |
| --- | --- |
| `AUDIT_DATA.json` | 数据计数、许可、test/local 排除、OOV 与上限 |
| `AUDIT_DEPLOYMENT.json` | 源码 68 文件 SHA、归档、传输清单、已知缺陷 |
| `AUDIT_MODELS.json` | 旧/现役模型 size/SHA/6MiB/输入 exponent/wfmt |
| `AUDIT_ARCHIVE.json` | 音频/代码包 gzip、条目、test/local 排除 |
| `STATUS.json` | 当前待命状态 |
| `GPU_GATE.md` | Codex 启动信号、余额/费率、3h/6.45 上限 |
| `RUNBOOK.md` | 收到信号后的 500 步/训练/导出/回收步骤 |
| `scripts/audit_standby.py` | 只读审计，生成上述 JSON |
| `scripts/gate_check.py` | 本地门禁；默认 BLOCKED，不联网/不建实例 |
| `scripts/inspect_mmrt.py` | 只读 mmrt header/wfmt/输入指数 |
| `scripts/check_smoke500.py` | 500 步日志检查（待执行） |
| `scripts/export_checks.py` | float/int8 导出检查（待执行） |
| `scripts/make_hashes.py` | 待命包 SHA 清单 |

## 运行（只读）

```powershell
cd C:\AITOY_NEW\Second_Generation\zcode-asr-train
..\english\.venv\Scripts\python.exe -I scripts\audit_standby.py
..\english\.venv\Scripts\python.exe -I scripts\gate_check.py
```

`gate_check.py` 当前必须返回非零（BLOCKED）。只有 Codex 写入明确的
`GATE_SIGNAL.json` 与 `deployment/INSTANCE.json`，且余额/费率新鲜、测试集
封存、上传授权后，才可能通过；本会话不会执行后续远程步骤。

## 边界

- 不操作 GPU/实例/SSH/控制台；Codex 掌握停表与控制台。
- 不上传任何数据；不上传无标注本机录音。
- 不用 test/dev 选权重或量化参数；test 保持封存。
- 旧 8000 int8 不因“保留为对象”而冒充能烧入 6 MiB 分区。
- 本会话未修改 `transition-20261206/asr-overnight/`、`english/`、固件、TF。
