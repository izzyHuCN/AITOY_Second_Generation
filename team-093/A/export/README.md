# 093-A 交付索引

| 路径 | 内容 |
| --- | --- |
| `patch/A-093-stream-early-commit.patch` | 固件补丁，路径 `main/*`，**相对 `092/board/fw`**，在 fw 目录内 `git apply -p1` |
| `patch/A-093-host-harness.patch` | 主机辅助补丁（`host.c`、`front90.cpp`），相对 `092/board`，不进固件 |
| `DIAGNOSTIC_FIELDS.md` | 逐块打点字段、任务归属、计时口径、板端输出格式、与 092 字段对应 |
| `SWITCHES_AND_TESTS.md` | 两项干预、开关方式、逐个开关对比、回退、补丁应用、测试命令、板端建议 |
| `trace.csv` | 主机逐块 trace，52 行（十段 × I1 关/开） |
| `tests.json` | 主机验证结果：十段真值、span 策略、帧边界、静默与短读、起点后移、尾部追加、失败清零、取消后下一轮 |
| `bounds_real.json` | 真实语音帧边界（15/16/17、31/32/33、47/48/49）三路径一致性 |
| `base_check.json` | 十段 092 基线复现 |
| `trace_check.json` | trace 自检（非负、单调、dec/sync ⊂ enc） |
| `board_timeline.csv` / `.json` | 由 092 记录值复算的十段板端时间线 |
| `board_projection.csv` / `.json` | 板端投影（保守口径 + 上界口径，含不确定性标注） |
| `scripts/` | 全部可重跑脚本的逐字节副本（依赖 `A/work` 仍在原位） |

板端数字全部是 092 记录值或由其算术推得的投影，**不是实测**；主机耗时没有外推到板端。
两项干预默认关闭（`T93_EARLY_DEFAULT=0`、`T93_WAKE_DEFAULT=0`），基线路径可回退。
