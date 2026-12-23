# D-093 超时与断点方案（本地 CPU 已实测，云端未测）

## 1　本地 CPU 短跑（本轮实际执行）

入口 `D/ready/fit93.py`，矩阵入口 `D/ready/matrix93.py`。

- **定时保存**：`--save-every N`（本轮 40）每 N 步把 `model / optimizer / 两个 Python 随机状态 / torch 随机状态 / 已完成日志 / 当前轮次顺序与游标` 写入 `<out>/resume.pt`。
- **墙钟保护**：`--max-seconds S` 到点后立即保存 `resume.pt`，把 `receipt.json` 的 `status` 写成 `timeout`，并以退出码 3 结束，不会写出半成品模型当作完成。
- **续跑**：`--resume` 从 `resume.pt` 的步数继续，抽样顺序与游标原样恢复，因此续跑后的批次序列与不中断时一致；`--out` 目录不会被重建，也不会覆盖别人的文件。
- **不自动删除**：输出目录已存在且未给 `--resume` 时直接报错退出，避免误覆盖已验收产物。

### 实测证据

同一入口、`--steps 6 --batch 4 --save-every 2 --max-seconds 6`：

1. 第一次运行在第 1 步触发墙钟保护，输出 `wall-clock guard hit at step 1`，退出码 3，回执 `status=timeout`。
2. 第二次加 `--resume` 运行，输出 `resumed at step 1`，补足到 6 步，退出码 0，回执 `status=complete`，覆盖统计 24 次抽样、24 条不同录音、0 重复。

结论：断点续跑在本机可用且不改变抽样序列。**未测**：并发多进程同时写同一 `--out`、磁盘写满、进程被强杀后 `resume.pt` 半写（当前实现不校验 `resume.pt` 完整性）。

## 2　若后续获授权上云（本轮未启动、未测）

沿用 092 已验收的形态，只列方案不执行：

- 上传包按 `UPLOAD_WHITELIST.json` 逐文件校验 SHA-256，分块续传，整包摘要通过后再解压。
- 远端训练用 `timeout -k` 限定总时长，`nohup` 后台运行并记录 pid；到点前主动落盘。
- 回传 `receipt.json / trial.tnm / train.pt` 时逐个文件比对摘要，中断后按偏移续传。
- **本轮没有启动任何云资源、SSH 或付费实例，也没有验证上述任何一条。**
