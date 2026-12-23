# 093-A 开关与测试命令

## 1. 两项干预

| 编号 | 名称 | 做什么 | 代码位置 | 默认 |
| --- | --- | --- | --- | --- |
| I1 | 提前提交稳定前缀 | 生产者发布 span 时，若右上下文已足够完成下一个编码器块，就把 span 终点扩到该块边界（上限是前端自己的 `f.end()`，绝不越过当前 VAD 端点） | `fw/main/live89.inc` 的 `chunkSpan93()` + `publish88()` | 关（0） |
| I2 | 通知唤醒 | 用 `xTaskNotifyGive` / `ulTaskNotifyTake(pdTRUE,1)` 取代 `vTaskDelay(1)` 轮询，减少推理任务的唤醒延迟 | `fw/main/live89.inc` 的 `publish88()`、`pull88()`、`accept89()` | 关（0） |

两项都不改音频、不改模型、不改分词、不减少候选、不缩短有效语音。I1 只在**前端已经认定有效**的范围内提前提交；I2 只改等待方式。

块边界依据：编码器块 j 需要从流起点起 `20480*j + 20520` 个样本（mel 行 `4*t2+3`，`t2 = 32j+31`）。`chunkSpan93(avail)` 返回当前已覆盖音频能完成的所有块所需的样本数。

## 2. 开关方式

**板端（编译期，推荐）**：`trace93.h` 里

```c
#ifndef T93_EARLY_DEFAULT
#define T93_EARLY_DEFAULT 0
#endif
#ifndef T93_WAKE_DEFAULT
#define T93_WAKE_DEFAULT 0
#endif
```

在 `app.cpp` 每轮开始处调用 `t93_switch(T93_EARLY_DEFAULT, T93_WAKE_DEFAULT);`。要启用就在 CMake 里加
`target_compile_definitions(${COMPONENT_LIB} PRIVATE T93_EARLY_DEFAULT=1)`，或直接改宏默认值。

**板端（运行时）**：任何时候调用 `t93_switch(1, 0)` / `t93_switch(0, 1)` / `t93_switch(0, 0)`，立即生效，不影响已记录的 trace。

**主机**：`lib.t93_switch(early, wake)`（`a93_tests.py` 已在用）。

## 3. 逐个开关的实测对比（主机仿真，非板端）

「发布时刻」= 完成该块的 span 的发布时刻，相对末活动帧，单位 ms；负数表示在末活动帧之前。

| 样本 | 帧数 | I1 关：各块发布时刻 | I1 开：各块发布时刻 | I1 触发次数 |
| --- | --- | --- | --- | --- |
| 0 | 15 | 280 | 280 | 0 |
| 1 | 18 | 440, 440 | 80, 440 | 61 |
| 2 | 25 | −480, 280 | −520, 280 | 2 |
| 3 | 40 | −1680, −400, 500 | −1720, −440, 500 | 4 |
| 4 | 14 | 380 | 380 | 0 |
| 5 | 14 | 280 | 280 | 0 |
| 6 | 49 | −1300, −1080, 300, 300 | −1300, −1120, 160, 160 | 58 |
| 7 | 49 | −2360, −1080, 480, 480 | −2400, −1120, 160, 160 | 63 |
| 8 | 49 | −2380, −1040, 400, 400 | −2420, −1140, 140, 400 | 63 |
| 9 | 49 | −2400, −1120, 480, 480 | −2440, −1160, 120, 480 | 65 |

**最后一个满块**（决定末段关键路径）的提交时刻变化：

| 样本 | I1 关 | I1 开 | 差 |
| --- | --- | --- | --- |
| 1 | 440 | 80 | 360 |
| 2 | −480 | −520 | 40 |
| 3 | −400 | −440 | 40 |
| 6 | 300 | 160 | 140 |
| 7 | 480 | 160 | 320 |
| 8 | 400 | 140 | 260 |
| 9 | 480 | 120 | 360 |

两种开关下**十段的帧数、裁剪、原始英文、LM、候选题号、声学分数、复用/丢弃计数完全一致**（`tests.json` 的 `span_policy.identical_results`），差异只在提交时刻。

I2 在主机上不可测（主机没有 FreeRTOS 任务与 tick），只做结构与代码级交付；板端需实测。

## 4. 回退

- 不打补丁 → 092 原路径。
- 打补丁但保持两个默认宏为 0 → 打点开启、行为与 092 一致（已用十段全等验证）。
- 运行时 `t93_switch(0, 0)` → 立即回到基线路径。

## 5. 补丁应用

**固件补丁**（`export/patch/A-093-stream-early-commit.patch`，路径相对 `092/board/fw`，条目为 `main/*`）：

```
# 把 092/board/fw 复制到一个可写目录，例如 <TMP>/fw
cd <TMP>/fw
git apply -p1 --whitespace=nowarn <A>/export/patch/A-093-stream-early-commit.patch
# 没有 git 时：patch -p1 < <A>/export/patch/A-093-stream-early-commit.patch
```

必须在 **fw 目录内**执行；补丁路径是 `main/xxx`，`git apply` 会按仓库根解析相对路径，直接在 `Second_Generation` 仓库根执行会找不到文件。

补丁内容：`main/engine.c`、`main/rt84.cpp`、`main/stream_engine89.inc`、`main/tasr_nemo.c`、`main/live89.inc`、`main/app.cpp` 六个改动文件 + 新增 `main/trace93.h`。不打补丁的其余 52 个文件逐字节未变（`a93_patch.py` 的 audit 会断言这一点）。

**主机辅助补丁**（`export/patch/A-093-host-harness.patch`，路径相对 `092/board`，改 `host.c` 与 `front90.cpp`）：只用于主机复现，不进固件。它依赖固件补丁里的 `trace93.h`（编译时 `/I` 指向 `fw/main`）。

补丁已由 `a93_patch.py` 双重验证：自实现的严格 unified-diff 应用器 + `git apply`（临时 git 仓库内），两者都逐字节还原私有工作树。

## 6. 测试命令

所有命令在 `C:/AITOY_NEW/Second_Generation` 下执行；`$py` 为
`<USER_HOME>/AppData/Local/Programs/Python/Python312/python.exe`，`$A` 为
`.../真人定向采集/093/A`。

```
& '$A\work\scripts\build93.cmd'                                  # 期望末行 BUILD_OK
& $py -B -X faulthandler '$A\work\scripts\a93.py'               # 期望 PASS baseline ten fixtures
& $py -B -X faulthandler '$A\work\scripts\a93_tests.py'         # 期望 PASS 52 trace rows
& $py -B -X faulthandler '$A\work\scripts\a93_bounds.py'        # 期望 PASS real-speech boundaries 9
& $py -B '$A\work\scripts\a93_check_trace.py'                   # 期望 PASS trace self check
& $py -B '$A\work\scripts\a93_board.py'                         # 板端时间线复算（只读 092）
& $py -B '$A\work\scripts\a93_final.py'                         # 板端投影（只读本目录产物）
& $py -B '$A\work\scripts\a93_patch.py'                         # 期望 audit ok + 两个 OK ... git verified
```

`export/scripts/` 下是这些脚本的逐字节副本（供复核与哈希）。它们用 `Path(__file__).resolve().parents[2]` 定位 `A`，所以从 `export/scripts` 也能直接运行，但依赖 `A/work` 仍在原位。

## 7. 板端使用建议（交给 C）

1. 先按默认（两个宏 0）烧一版，确认 `A93 HEAD` / `A93 BLK` 能正常输出、且 092 既有行不受影响。
2. 再单独开 I1（`T93_EARLY_DEFAULT=1`），用 092 的实板对照流程重跑十段，比 `A93 BLK` 的 `ready_us/submit_us/done_us` 与 `A92 RANK`、`A83 DONE`。
3. 最后单独开 I2（`T93_WAKE_DEFAULT=1`），看 `wakeups` 计数与 `wait_us` 的变化。
4. 任何一次开关组合下，十段的帧数、裁剪、原始英文、LM、候选题号、声学分数都必须与 092 一致。
