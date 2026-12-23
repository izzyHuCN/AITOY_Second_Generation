# 093 B 接入说明（给 C）

本目录交付 7000 题声学检索的源码、索引、槽位表、元数据与主机实测结果。检索语义与 092 完全一致：整句 CTC 声学打分，不做 ASR 改写、词典替换或回答决策，不使用期望题号，未触碰语义匹配与保护。

## 1 文件

- `rank93.cpp` 检索实现，替换 `092/board/fw/main/rank92.cpp`。
- `bank7000.h` 7000 题索引：`uint32_t starts83[7001]`、`uint16_t labels83[73756]`、`MAX83 25`、`RANK93_ROWS 7000`，以及 `soft83`/`exp83` 查表。
- `bank5000.h`、`bank5000frozen.h` 两个 5000 题基线，见第 6 节。
- `slots.csv` 列 `slot,id,answer_id,normalized,sha256`，`sha256` 为回答 PCM 摘要。
- `metadata.json` 索引与工作区实测；`results.json` 全部主机实测结果。

## 2 编译

- 板端把 `rank93.cpp` 放进 `main/`，`bank7000.h` 与其同目录；默认 `RANK93_BANK="bank7000.h"`，可用 `-DRANK93_BANK="..."` 覆盖。
- 保留 092 的 `/O2 /std:c++17 /EHsc /fp:strict`。
- **不要**定义 `RANK93_HOST_UNBOUNDED`，那是主机测量专用，会放宽 64 KiB 断言。
- 可选 `-DRANK93_CHUNK=n`：默认等于 `RANK93_ROWS`，即整库单堆；设小则分块扫描，结果不变，见第 5 节实测。

## 3 ABI

与 092 相同的四个符号照旧导出，`engine.c` 的调用点不用改：

```c
extern "C" int rank91bytes(void);
extern "C" int rank91(const float *z,int frames,int ids[3],int scores[3]);
extern "C" int tighter91(const float *z,int n,int *ids,int *scores);
extern "C" int exhaustive91(const float *z,int frames,int ids[3],int scores[3]); /* 仅主机 */
```

新增两个只读查询，便于调用方不再写死行数：

```c
extern "C" int rank93rows(void);   /* 7000 */
extern "C" int rank93chunk(void);  /* 实际分块长度 */
```

返回值与 092 一致：非负为本次访问的候选数（visits），负值为错误。

| 返回值 | 含义 |
|---|---|
| -1 | 参数错误：指针为空、`frames<1` 或 `>152`、scratch 未 4 字节对齐 |
| -2 | logits 含 NaN/Inf，或绝对值超过 1e12 |
| -3 | 被 `cancelled83()` 取消 |
| -4 | 工作区申请失败 |
| -5 | `tighter91` 的新区间上界出现非有限值 |

`ids` 为 1..7000 的题号，`scores` 为 `round(score*1e6)` 的整数（百万分之一），空位为 0。

## 4 engine.c 必须改的一处

092 的 `sane92()` 把行数写死成 5000：

```c
if(visits<1||visits>5000)return 0;
if(id<1||id>5000||trace84.scores91[i]>100)return 0;
```

7000 题库下必须换成 7000，建议直接用 `rank93rows()` 取值。否则长输入的 `visits` 会超过 5000，被判为异常并触发回退重算。

## 5 工作区

- 每次调用只申请一块，板端 `heap_caps_malloc(sizeof(Work83), MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT)`，主机 `malloc`；申请失败返回 -4，不做二次尝试、不越界。
- 主机 MSVC `/O2` 实测：

| 配置 | sizeof(Work83) | alignof | 相对 65536 余量 |
|---|---:|---:|---:|
| 7000 题整库单堆（交付默认） | 63716 | 4 | 1820 |
| 5000 题基线 / `RANK93_CHUNK=5000` | 51716 | 4 | 13820 |

- 布局：`mass/tilt/cost/prob` 各 1025 float（偏移 0），`union{bound[CHUNK]; ends[1024]}`（偏移 17616），`uint16_t idx[CHUNK]`，`int visits`，`float spans[1024]`。7000 题下 `bound` 28000 字节、`idx` 14000 字节。
- 对齐要求 4 字节，`apply93` 入口用 `((uintptr_t)scratch&3)` 强制检查；实测偏移 1/2/3 字节一律返回 -1，偏移 0/4/8 结果与访问数完全相同。
- 并发：工作区不共享。4 线程同时检索峰值 4×63716=254864 字节，结果逐位一致。
- 092 的 `{float bound; int idx;}` 条目在 7000 行下需要 77716 字节，超出 64 KiB 预算。因此改为 `float bound[]` 与 `uint16_t idx[]` 两个平行数组（合计 42000 字节），自然对齐，无打包访问。

## 6 两个 5000 基线的区别

- `bank5000frozen.h` 由 `090/voice/index.csv` 重建，与 `092/board/fw/main/rank91bank.h` 的 `starts83`、`labels83` 逐项相等（5001 起点、49620 标签、最长 25）。用它检索，十段公开输入的前三题号与分数和 091 参考完全一致。
- `bank5000.h` 是 `092/voice/index.csv` 的前 5000 行，与 7000 库同源同序同分词器。它**不是** 092 冻结库：090 的 5000 行是另一个子集，首个差异在第 1042 行。
- 5000 对 7000 的排名可以变化，这是库扩大所致，不是实现错误。十段里只有第 6 段前三题号变化：`[621,2851,4301]` 变为 `[5153,621,2851]`。

## 7 索引要点

- `starts83` 必须是 `uint32_t`。7000 题需要 73756 个标签槽，`uint16_t` 偏移从第 6339 行（0 起）开始回绕，首个越界值 65553。
- `labels83` 保持 `uint16_t`：标签 id 实际范围 1..1022，不含 0（未知）与 1024（blank）。
- 无填充合计 `2*73756 + 4*7001 = 175516` 字节。
- 首槽 `starts83[0]=0`，末槽 `starts83[7000]=73756`；最长题 25 个 token，`MAX83=25`，`eval83` 的 `dp[2*MAX83+1]` 不越界。

## 8 未做

未上板、未计时、未刷写、未读写 TF、未录音、未启动任何外部资源。全部数字均为本机主机实测。