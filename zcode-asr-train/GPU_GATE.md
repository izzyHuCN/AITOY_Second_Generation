# GPU 启动门禁（待命）

## 当前状态

**BLOCKED**。`scripts/gate_check.py` 默认退出码 2；原因：

- 没有 `GATE_SIGNAL.json`；
- 没有 `transition-20261206/asr-overnight/deployment/INSTANCE.json`；
- 没有新的实时余额/费率记录；
- 未确认 `test_set_sealed`/`upload_authorized`。

本会话不会创建实例、不会连接旧 SSH、不会上传数据。

## 只有 Codex 明确启动信号后

`GATE_SIGNAL.json` 必须包含（只写字段，不写私钥/密码）：

```json
{
  "codex_authorized_start": true,
  "owner": "codex",
  "instance_id": "<new-instance-id>",
  "ssh_host": "<do-not-print-in-chat>",
  "ssh_port": 22,
  "ssh_user": "<user>",
  "rate_cny_per_hour": 2.09,
  "balance_cny": 6.45,
  "max_hours": 3,
  "max_cost_cny": 6.45,
  "balance_checked_at": "2026-12-06T...+08:00",
  "rate_checked_at": "2026-12-06T...+08:00",
  "test_set_sealed": true,
  "upload_authorized": true,
  "board_pass_claimed": false
}
```

`INSTANCE.json` 必须由 Codex 写入同一 `instance_id` 和 `owner=codex`，并明确
远端唯一写入目录。旧关闭 SSH 端点不得复用，不得自行另开实例。

门禁检查：

1. 信号与实例 owner/id 一致；
2. `max_hours <= 3`、`max_cost <= 6.45`；
3. `rate * max_hours <= 6.45`；
4. `balance >= max_cost`；
5. 余额/费率时间戳在 15 分钟内；
6. test 封存、上传授权、不得宣称实板通过；
7. `AUDIT_DEPLOYMENT.json` 为 pass。

通过只表示文件一致；实际开表、控制台、关机仍由 Codex 掌握。Zcode 不自行
创建实例/停止实例。

## 预算

- 已确认上限：单次最多 3 小时、6.45 元。
- 示例费率 2.09 元/小时：3h = 6.27 元，留 0.18 元余量；实时费率可能变化，
  必须重新核对余额与费率。
- 上传、安装、回收均计入租用时间；先 500 步检查，再决定是否继续。
- 不使用 test 集选权重/量化；104/136 独立 heldout 只做最终评估。

## 禁止

- 不创建实例、不连旧 SSH、不绕过 Codex。
- 不上传无标注本机录音/1052 local_only。
- 不把旧 8000 int8 直接写入 6 MiB 分区或宣称可烧。
- 不用“PCM/主机 WER”宣称实板通过。
