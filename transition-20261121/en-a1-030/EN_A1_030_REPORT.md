# EN-A1-030 报告：有限告别词形、Talk 精确路由与 barge-in 诊断采样

日期：2026-11-24
状态：代码、冻结校验与文档完成；真实麦克风三场景对照尚未执行。

## 1. 本次改了什么

### 1.1 Goodbye 只补真实出现过的有限词形

029 的 Goodbye 白名单没有覆盖 2026-11-24 BGM 中的 `by byay`、`bye by`、`bu bay`、`good byy`、`good byye`。030 在 `english/bargein.py` 的 `_EXTRA['Goodbye']` 增加这 5 个词形，仍不做 startswith 或开放模糊匹配。

没有把 `stock` 收作 Stop，也没有收 `do`/`dog`/`ba ba`；这些都是本轮明确反例。离线检查中 `command_from_text('bye byye')` 仍是 None（compact 后为 `byebyye`，不在白名单）；若下一轮真实日志出现，再按日志评估，不在本轮先开口子。

### 1.2 Talk 的 byebye 精确路由

`Router.SLEEP` 加入精确的 `byebye`；`bye bye` 保持原行为。`holiday_dialogue` 的路由检查确认两者都到 `action='goodbye'`，`by the way` 仍不是 goodbye。

### 1.3 barge-in 保存 raw / clean / reference

029 只有 bargein_asr 文本和少量指标，无法区分 AEC 错帧、端点截断和模型听错。030 在 `BargeInMonitor` 中：

- 每帧保存 raw、clean16、reference 三元组；
- 按采集时间取 reference，和 clean 一起裁剪到同一段；
- ASR 后记录 `raw_rms`、`clean_rms`、`reference_rms`、`duration_s`、`reference_samples`、`aec_available`；
- 显式开启 `--save-asr-samples` 且目录存在时，写 `bargein_NNNN_generation_G_raw.wav`、`_clean.wav`、`_reference.wav` 与 manifest；
- 未 opt-in 时不写文件，也不发 `bargein_diagnostic_saved`。

manifest 包含三路 PCM 指标与 SHA256、ASR 统计、`reference_available`、`aec_available`、`recording_opt_in=true`、`local_only=true`；样本只落在 `english/output/asr-captures` 下的新会话目录，不上传。

### 1.4 运行时接线与校验器

`holiday_runtime._start_bargein(g)` 把 `generation=g, asr_samples=self.asr_samples` 传给 monitor。`english/run.ps1` 的 `-Check` 改指 `transition-20261121/en-a1-030/verification-tools/verify_runtime_030.py`，报告前缀改为 `en-a1-030-`。

## 2. 验证证据

| 项 | 结果 |
|---|---|
| py_compile（bargein、router、asr_diagnostics、holiday_runtime） | 通过 |
| `.tmp/test_bargein_logic.py` | 通过 |
| `.tmp/test_runtime_voice.py` | 通过（Stop 原位暂停、Continue 原位恢复、Goodbye 关全部通道且不播 TTS） |
| `.tmp/test_voice_race.py` | 通过（旧 close 不停新 monitor） |
| `.tmp/test_bargein_diagnostics.py` | 通过（三路 WAV + manifest；样本 7,360，三路一致） |
| `english/run.ps1 -Check` | `passed=true`，`devices_opened=false` |
| 冻结项 | 543 |
| route_checks | 912 |
| freeze_sha256 | `5080e45ac392d4ff90d10a8f855147dd8bf5ebfe5004bc11d20274895202cf76` |
| 新 flag | `en_a1_030_farewell_variants` / `aec_diagnostics` / `sample_manifest` 全 true |
| 最终报告目录 | `english/reports/en-a1-030-056c3a7baad848dcac00e447e952d51d/` |

030 校验器自身先暴露了两个问题：AEC fixture 的 52,000 超出 int16，以及事件列表混有 2 元组/3 元组；两处都是校验脚本缺陷，已改为 22,000 和按位置取值，不是运行时缺陷。修正后完整检查通过。

## 3. 产物哈希

| 文件 | 字节 | SHA256 |
|---|---:|---|
| english/asr_diagnostics.py | 5,194 | 2cf42f9f58deac43db29a1dcef792e2ac3ad76ea13a8479dd2a269956950ace4 |
| english/bargein.py | 9,834 | 6cd921083e982f3a34943609bac93dbd824bd8b6f51f3508bd9e5223a1785a85 |
| english/holiday_runtime.py | 20,119 | 6ca12916d238183fde7172cbd5e55f052c4567e98d0f5e32c0265e41637bb77e |
| english/router.py | 9,703 | c8f456087ab3fd7da2568a5859eb3b5cda99381f0d0eb7f21d0671a6fb89bc94 |
| english/run.ps1 | 2,426 | 8317af36b3a33cd9eb75c9f7ca52ac0529220ab7d06b31b1d4cce2d6e5bc3522 |
| FROZEN_RUNTIME_030.json | 110,703 | 5080e45ac392d4ff90d10a8f855147dd8bf5ebfe5004bc11d20274895202cf76 |
| verify_runtime_030.py | 48,738 | 3f09542b50afdadf20ab666ba9fe9e9d5e6df1a819cc6b12a9ecd82f094a0f42 |
| en_a1_030.patch | 15,110 | c797a807d426d1210056cd887ecddc96aaf44a01faf810763b2f5bce6f65e882 |

## 4. 未验证与风险

- **尚未打开真实麦克风**；stop/continue/bye bye 在静音、BGM、故事三个场景的声学识别率、误触发、AEC 质量、阈值 450 都未在本轮验证。不能把离线文本用例当作通过。
- 030 只保存诊断，不改变 AEC 算法；真实声卡仍有输出缓冲延迟，reference 仍可能偏一帧。下一轮 raw/clean/reference 三路文件就是用来做离线对齐的证据。
- 故事 stop 在 029 中已经能暂停一次（generation 211），但 `stock` 没有命中；030 没有把 `stock` 收作命令，因此下一轮如果 ASR 仍写 `stock`，故事 stop 仍会失败。这是有意保持的负例边界。
- `bye byye` 仍未命中；若真实日志稳定出现，再补有限词形，不预先开放。
- PC 原型不代表 ESP32-S3；板端 AEC/MultiNet、RTF、内存、发热仍要等 3.1 板到后单独验证。

## 5. 下一步

1. 提交并推送 030 到私有仓库。
2. 用户说“启动”后，按 CHANGE_PLAN 第 5 节的静音/BGM/故事三场景复测卡做真实声学对照。
3. 分析 `bargein_NNNN_generation_G_*.wav` 与 manifest，先判断是参考错帧、端点截断还是模型听错，再决定下一步修 AEC、切段还是命令表。
