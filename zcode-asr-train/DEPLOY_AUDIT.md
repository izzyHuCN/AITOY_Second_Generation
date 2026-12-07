# 部署包审核

来源：`transition-20261206/asr-overnight/deployment/`
结论：代码/音频归档完整且 SHA 匹配；但预算、依赖、OOV 和导出问题必须在
真正启动前修好。

## 1. 归档

| 文件 | bytes | SHA-256 | 结果 |
| --- | ---: | --- | --- |
| `code-upload.tar.gz` | 4,106,408 | `59C4F1AE...B411B17` | 68 文件，元数据匹配 |
| `audio-upload.tar.gz` | 2,501,965,701 | `B8B4459E...FD07FA2` | gzip OK，31,857 条 |

- 音频包 test 条目 0、`asr-captures` 0。
- `SOURCE_MANIFEST.json` 68 文件，逐文件 SHA 无不匹配。
- 音频包条目数 = `AUDIO_TRANSFER.jsonl` 行数 = 31,857。
- 未上传、未解包到生产路径。

## 2. 代码/脚本缺陷（待修）

1. `run_job.sh` 6300+900+1500 = 8700 s（2h25），加上上传/bootstrap/下载会逼近
   3h；必须留足回收时间。
2. `bootstrap.sh` 直接 `pip install` 无 constraints，可能替换镜像 CUDA torch；
   必须先验证 torch 并用 constraints/`--no-deps` 保护。
3. `verify_inputs.py` 对每个文件 `read_bytes()`；大文件峰值内存高，改为流式
   SHA。
4. `WordPiece.encode` 第 87 行静默跳过未知字符；必须计数/过滤并报告。
5. `zero_infinity=True` 可掩盖不可对齐/重复标签；必须显式检查重复 CTC 目标
   所需帧数，不能只靠该开关。
6. `export_job.sh` 只导出 int8；旧 9.78 MB 研究导出超出 6 MiB，必须在文件内
   标 research-only，不能按 int4/CB4 命名。
7. `INSTANCE.json` 不存在；没有远端 owner/SSH；不得自行创建实例。

## 3. 模型

- 旧 `citrinet256_int8_8000.mmrt`：9,776,704 B，SHA `9816D267...`，
  `input_exponent=-4`，wfmt 全 0（INT8），**超出 6 MiB 3,485,248 B**。
- 旧 `citrinet256_int4_8000.mmrt`：同 9,776,704 B，wfmt 全 0，**不是实际 CB4**。
- `model_8000.pt`：39,562,823 B，SHA `7CF0869C...`。
- 现役 `english/models/citrinet256_int4.mmrt`：5,991,232 B，SHA `BDB6BE06...`，
  `input_exponent=-5`，wfmt 1（CB4 标记）——与旧 8000 不是同一模型。
- 没有旧 8000 模型 flash receipt；不得宣称旧 8000 已在 6 MiB 板端通过。
