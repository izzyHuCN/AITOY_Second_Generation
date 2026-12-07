# 四条协作线状态快照（2026-12-06）

主线：旧 Harness 8000 步 ASR 模型先在旧板实测。达到需求后可以不启动新训练。新增语音数据 1 GB 只作补充集。GPU尚未租用。

| 协作线 | 输出路径 | 状态 | 下一步 |
|---|---|---|---|
| Harness A：旧训练数据与烧录历史审计 | `C:\AITOY_NEW\harness-old-audit\` | DONE。36/36输入存在，9个交付文件SHA复核0不匹配。flash logs、读回分区表、启动日志一致指向旧8000模型从未写板。 | 作为实板复测的历史基线。此输出在AITOY_NEW根目录，不在Second_Generation。 |
| Harness B：新增<=1GB补充语料审计 | `Second_Generation/transition-20261206/asr-overnight/harness-new-data/` | DONE。最新版27项输入，LibriSpeech train-clean-5 1,519句/28人/5.31h/344,648,212B/CC BY4.0。未发现可用的新儿童语音。Codex重跑92项检查，0失败。上传仍blocked。 | 保留作条件补充，旧模型实板结果后再决策。 |
| Zcode A：新ASR训练待命审计 | `Second_Generation/zcode-asr-train/` | DONE。部署/数据包审核通过，费用/上传门禁BLOCKED；未租GPU、未上传、未训练。 | 旧模型板测有明确缺口后才由Codex启动。 |
| Zcode B：旧模型板端候选 | `Second_Generation/zcode-legacy-board/` | DONE。独立构建，MANIFEST 23/23匹配。候选分区10MiB；普通app 2,916,432B；自测app 3,005,904B；模型9,776,704B。未烧录、未开串口。 | 候选交给Codex实板验证。 |

## Codex板端检查

Zcode用Git Bash清除MSYSTEM变量后通过同一 pinned ESP-IDF 5.5.5成功构建，解决Codex先前工具启动错误623。旧成人固定PCM仍有回归：current为 `go forward ten meters`，旧8000 int8为 `go forw ten meters`。自测候选保留原断言，预期 `match=0`。

Zcode提供与当前板读回对应的回滚 partition/app/model副本，原分区表SHA前3,072B与板备份匹配。COM11读身份首次PermissionError 13；用户确认释放后重试仍显示busy。目前尚未读MAC/Flash ID/分区表，未写入Flash。板实测需等端口真正空闲。

## 外部会话可见性

四条会话回执与对应交付已收到。Node Repl UI无法启动，Desktop Commander无连接设备，故状态按本地交付文件、HASHES和可复跑脚本核验。

## 自动跟进

用户已要求取消自动化。Codex App对automation `c7472cb8-6494-4403-a84e-9c21a3f6e2e5`返回 `deleteStatus=deleted`，本地 `AUTOMATION_RECEIPT.json` 已更新为 `DELETED`。

## COM11诊断修正（2026-12-06）

已更正状态口径：`PermissionError 13`仅说明当前esptool进程无法打开COM11，不足以判断有进程占用。四条伙伴回执均声明未开串口；此前Codex监听会话已不在活动命令列表。当前环境只枚举到执行shell，CIM无权访问，Desktop Commander无连接设备。故串口实际句柄持有人未知，也不能从本会话安全关闭未知程序。没有写Flash或再按RESET。
