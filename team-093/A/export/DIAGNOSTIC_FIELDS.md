# 093-A 诊断字段说明

本文件描述 A 单新增的逐块打点：字段含义、所属任务、计时口径、输出格式，以及与 092 既有字段的对应关系。
打点全部是**追加式**的：没有移动 `Trace84` 的任何字段，也没有任何推理结果依赖这里声明的内容。

## 1. 代码位置

| 文件 | 作用 |
| --- | --- |
| `fw/main/trace93.h` | `t93_block`（每块 16 字段）、`Trace93`（汇总 + 24 块缓冲）、导出 API、两项干预的编译期默认宏 |
| `fw/main/rt84.cpp` | `trace93` 存储、访问器 `t93_reset/span/add_wait/add_xfer/add_front/add_sync/chunk/invalidate/avail/switch/dump/head`，以及 `t93_early` / `t93_wake` 两个开关 |
| `fw/main/tasr_nemo.c` | 环形缓冲搬运（xfer）、前端推进（front）、每块总时长/编码/解码（chunk） |
| `fw/main/stream_engine89.inc` | 每个 span 的就绪/提交/等待、失效原因、最终可用 |
| `fw/main/live89.inc` | 生产者发布时刻（`spanTime89` → `spanTime88()`）、干预 I1 提前提交、干预 I2 通知唤醒 |
| `fw/main/app.cpp` | 每轮结束后一次性汇总打印 `A93 HEAD` / `A93 BLK` |

## 2. 时钟与打印纪律

- 所有时间戳取 `clock83()`：板端是 `esp_timer_get_time()`（单调微秒），主机是 `clock()` 换算的微秒。
- 没有任何 `printf` 出现在热循环里。整轮结束后在 `A83 DONE` 之前输出 `A93 HEAD` 一行、`A93 BLK` 每块一行。
- `A93` 是全新前缀，不影响 092 既有行（`A83 *` / `A92 *`）的解析。
- `t93_reset()` 在每轮开始时清零；`trace93.epoch_us` 是本轮起点，`trace93.capture_us` 是采集侧锚点（板端 `mic ? c.start : epoch88`，主机恒为 0，因为主机没有采集任务）。

## 3. 任务归属

| 侧 | 任务 | 产生的字段 |
| --- | --- | --- |
| 采集 | core1：`record()` 每 20 ms 推 320 样本，跑 Front88 + Retry91，再 `publish88()` | `ready_us`（发布时刻，经 `spanTime88()` 传给推理侧） |
| 推理 | core0：`pull88` → `feed` → `finish` → `accept89` → 排名 | `submit_us`、`wait_us`、`xfer_us`、`front_us`、`enc_us`、`dec_us`、`sync_us`、`done_us`、`avail_us` |

主机没有采集任务，因此主机 trace 里 `ready_us == submit_us`、`wait_us == 0`、`capture_us == 0`；板端这三项才有意义。

## 4. 每块字段（`t93_block`，16 个）

| # | 字段 | 类型 | 含义 | 侧 |
| --- | --- | --- | --- | --- |
| 0 | `index` | int | 该块第一行的编码器帧号（16 帧一块时为 0/16/32/48） | 推理 |
| 1 | `rows` | int | 本块行数（满块 16，尾块为余数） | 推理 |
| 2 | `span_a` | int | 完成本块的那个 span 的起点（样本） | 采集 |
| 3 | `span_b` | int | 该 span 的终点（样本） | 采集 |
| 4 | `kind` | int | 0 = 稳定前缀；1 = 尾部试算；2 = 最终 | 采集 |
| 5 | `reason` | int | 失效原因：0 无；1 起点后移；2 终点收缩；3 尾部试算被拒 | 推理 |
| 6 | `ready_us` | int64 | 采集任务发布该 span 的时刻（板端 `spanTime88()`） | 采集 |
| 7 | `submit_us` | int64 | 推理任务开始喂该 span 的时刻 | 推理 |
| 8 | `wait_us` | int64 | 记到本块的 `pull88` / `accept89` 等待 | 推理 |
| 9 | `xfer_us` | int64 | 环形缓冲搬运（feed 内拷贝） | 推理 |
| 10 | `front_us` | int64 | 前端：mel + conv0 + im2col + conv2，以及块前的 sub/stack 投影 | 推理 |
| 11 | `enc_us` | int64 | 编码器整块调用时长 | 推理 |
| 12 | `dec_us` | int64 | head emit + 解码步（**包含在 `enc_us` 内**） | 推理 |
| 13 | `sync_us` | int64 | 工作线程 join 等待（**包含在 `enc_us` 内**） | 推理 |
| 14 | `done_us` | int64 | 本块编码完成时刻 | 推理 |
| 15 | `avail_us` | int64 | 结果被最终裁决接受、可用时刻 | 推理 |

### 口径规则（务必先读）

1. `dec_us` 和 `sync_us` 是在 `s_encode_chunk` **内部**测的，已经算进 `enc_us`。它们单独列出是为了看构成，**不能再从 `enc_us` 里减掉**。
2. `front_us = 前端累计(记到本块) + (块总时长 − enc_us)`，其中「块总时长 − enc_us」是 sub/stack 投影，不含编码器。
3. `wait_us`、`xfer_us` 不计入块总时长，是独立列出的推理侧开销。
4. `ready_us / submit_us / done_us / avail_us` 是绝对时间戳（相对 `epoch_us`），不是时长。
5. `avail_us` 只在最终裁决通过后由 `t93_avail()` 回填；被失效的块没有 `avail_us`。

自检脚本 `a93_check_trace.py` 会断言：所有时长非负、`ready ≤ submit ≤ done ≤ avail`、同一样本内 `done` 单调、`dec/sync ⊂ enc`。

## 5. 汇总字段（`t93_head`，16 个）

| # | 字段 | 含义 |
| --- | --- | --- |
| 0 | `blocks` | 本轮记录到的块数（失效会清零重记） |
| 1 | `spans` | 收到的 span 数 |
| 2 | `early_commits` | 干预 I1 触发提前提交的次数 |
| 3 | `wakeups` | 干预 I2 收到通知的次数 |
| 4 | `resets` | 失效（重算）次数 |
| 5 | `epoch_us` | 本轮 `t93_reset()` 时刻 |
| 6 | `capture_us` | 采集起点（板端；主机为 0） |
| 7 | `early` | I1 当前开关值 |
| 8 | `wake` | I2 当前开关值 |
| 9 | `cur_a` | 最近一个 span 起点 |
| 10 | `cur_b` | 最近一个 span 终点 |
| 11 | `cur_kind` | 最近一个 span 类型 |
| 12 | `acc_wait_us` | 尚未归属到块的等待累计 |
| 13 | `acc_front_us` | 尚未归属到块的前端累计 |
| 14 | `disc_blocks` | 被失效丢弃的块数 |
| 15 | `disc_us` | 被丢弃块的工作量（`enc_us + front_us`，不含重复计的 dec/sync） |

## 6. 板端输出格式

```
A93 HEAD <token> <blocks> <spans> <early_commits> <wakeups> <resets> <epoch_us> <capture_us> <early> <wake> <cur_a> <cur_b> <cur_kind> <acc_wait_us> <acc_front_us> <disc_blocks> <disc_us> <start>
A93 BLK  <token> <i> <index> <rows> <span_a> <span_b> <kind> <reason> <ready_us> <submit_us> <wait_us> <xfer_us> <front_us> <enc_us> <dec_us> <sync_us> <done_us> <avail_us>
```

- `HEAD` 末尾的 `start` 是 092 的相对锚点（末活动帧时刻），用它把绝对时间戳换算成 092 的「相对末活动帧」口径。
- `BLK` 的 `<i>` 是块序号（0 起）。
- 两行的格式串与实参个数已用 `cl /W4` 单独校验过，无告警。

## 7. 与 092 既有字段的对应

| 092 字段 | 093-A 对应 |
| --- | --- |
| `committed_samples` | `trace84.reused` |
| `wait_for_pcm_us` | `trace84.ahead_us` |
| `frames_before_final` | `trace84.staged` |
| `crop_resets` | `trace84.hot` |
| `encoder_us` | `trace84.stage_us[0]` |
| `frontend_us` | `trace84.stage_us[1]` |
| `first_chunk_rel_us` / `last_chunk_rel_us` | `trace84.stage_us[2]` / `[3]`（相对末活动帧） |
| `voice.early_ms` | 尾部试算发布时刻（相对采集起点） |

## 8. 主机 `trace.csv` 列

`sample, early, frames, crop_a, crop_b, last_ms, events, early_commits, publish_frame, publish_ms_rel,` 后接上面 16 个块字段。
`early` 是当时的 I1 开关；`publish_ms_rel` 是完成该块的 span 的发布时刻相对末活动帧的毫秒数（主机仿真值，不是板端实测）。
