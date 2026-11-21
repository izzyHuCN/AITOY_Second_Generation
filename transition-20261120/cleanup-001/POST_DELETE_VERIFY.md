# 删除后复核与回档核验（2026-11-20 17:48）

执行者：root（lead）。只读核验 + 已授权的两项删除；未改代码、未构建、未开麦克风/声卡/串口/烧录。

## 一、transition-20261117（已删）

| 项 | 值 |
|---|---|
| 绝对路径 | `C:\AITOY_NEW\Second_Generation\transition-20261117` |
| 删除前 | 4,420 文件 / 6,941,046,746 B（6.464 GB 逻辑） |
| 删除前清单 | `transition-20261120/cleanup-001/deleted-20261120/DELETED_MANIFEST.tsv`（4,420 行，含 relative_path/bytes/sha256） |
| 删除方式 | `Remove-Item -LiteralPath ... -Recurse -Force`，路径先 Resolve-Path 校验 |
| 删除后 | `Test-Path=False`；`Get-ChildItem` 无残留 |
| C: 可用空间 | 111.541 → **111.792 GB（+0.251 GB）** |
| 为什么不是 +6.46 GB | 该目录逻辑大小 6.464 GB，但 C: 启用 NTFS 压缩、且部分文件与快照/其它目录存在硬链接；实际释放按磁盘可用空间计。不要对外宣称释放 6.46 GB。 |

### 回档路径

- 快照 release：`https://github.com/izzyHuCN/aitoy-archive/releases/tag/second-generation-20261120-v1`
- 快照 tar：`second-generation-20261120.tar`，4,125,067,264 B，SHA256 `f4993373aa08f948a3ef37a06e727d61272ca5a1a39ab26a0272216349158283`
- 快照 `package.json`：`file_count=25416`、`dir_count=2229`、`logical_bytes=15018073156`、`unique_bytes=4098748318`、`release_basis=EN-MATCH-021`
- 回档时解到**全新空目录**，不要覆盖现役工作区；按 `RESTORE.md` 与 `MANIFEST.tsv` 校验。
- 快照已包含 `transition-20261117`（清理前 stage\TREE 顶层有该目录）；归档仓库 `izzyHuCN/aitoy-archive` 本身只是文档/会话归档，**不是** 4.1 GB 快照，别把两者混淆。

## 二、三份 isolated-runtime：复核后不删

路径：
1. `english/reports/en-holiday-freeze-check-001/independence/isolated-runtime`
2. `english/reports/en-holiday-final-check-002/independence/isolated-runtime`
3. `english/reports/en-holiday-frozen-check-003/independence/isolated-runtime`

| 项 | 值 |
|---|---|
| 每份 | 60 文件 / 120,138,xxx B（约 114.57 MB） |
| 三份合计 | 约 229 MB（3×114.57 MB 逻辑） |
| 全量 SHA256 对比 | 001 vs 002：3 个文件不同（`PROBE_RESULT.json`、`holiday_dialogue.py`、`holiday_runtime.py`）；001 vs 003：4 个文件不同（多 `holiday_app.py`） |
| 结论 | **不是完全重复副本**；它们是不同冻结检查时点的独立运行时，删掉会丢失历史差异证据。229 MB 不值得冒这个险，**三份全部保留**。 |

对比证据：`transition-20261120/cleanup-001/deleted-20261120/DUPLICATE_RUNTIME_COMPARISON.json`。

## 三、当前清理账（口径分开）

| 阶段 | C: 可用 | 说明 |
|---|---:|---|
| 清理前（17:00） | 97.206 GB | — |
| 四个大目录 + 小项后（17:13） | 111.757 GB | 实测 +14.551 GB |
| 删 transition-20261117 后（17:48） | 111.792 GB | 再 +0.251 GB |

- 本轮没有删 `harness`、`production_library`、`english/reports` 三份 runtime、`transition-20261115/16/18/19/20`、`First_Generation`、`coordination`。
- 删 `transition-20261117` 后，`harness/stage_b_prefix_audit.py:7` 与 `harness/M031_AGENT_DONE.json` 的历史路径引用会断；这是已知代价，回档快照可恢复。

## 四、未决

- 是否还要继续删 `harness`（1.313 GB）或其它候选，等用户明确；本轮未动。
- 原始儿童录音 `english/output/asr-captures`（280 文件 11.7 MB）不在快照内，仍只在本机；不要删。
