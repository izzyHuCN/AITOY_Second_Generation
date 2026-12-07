# 旧 8000 普通候选：已启动，首轮实板结果

沙箱外读取 COM11，确认 ESP32-S3 v0.2、MAC a4:cb:8f:ee:26:50、16 MiB Flash。三份指定文件完整 SHA-256 均匹配。只写 0x8000（分区表，3,072 B）、0x10000（普通 app de6cbf90…ef9ec3，2,916,432 B）、0x310000（旧模型 9816d267…de98，9,776,704 B）。esptool 三段均报告 `Hash of data verified`，退出码 0。未写 bootloader/NVS/PHY，未整片擦除。身份核对和烧录日志分别为 `board-id-20261206-135143.log`、`flash-candidate-20261206-135143.log`。

候选原始串口日志 `candidate_old-20261206-135532.serial.log`，从用户手动 RESET 前开始采集。

启动日志第 181 行实际确认 `SHA256=9816d267c54434674275472d6aff7dd243fbc07d90b7e1d68f13d658fd23de98 bytes=9776704 partition_bytes=10485760 input_exp=-4 out_valid=257 out_channels=272`。第 192 行 `READY sd=1 psram=4291656 internal=172523`。采集开头有两条 `POWERON`，第一次在短语加载期间中断；第二次达到 READY，未见看门狗、模型或 PSRAM 失败。首次中断原因未确认。

用户报告同一批句子全覆盖，但实际乱序。用户身份标记为成人替代；无儿童真人、录音播放或 PCM 文件。本轮从 U9 长按开启到 U9 长按退出，记录 21 条正常监听转写及另外 27 条播报监听 ASR。预计句集 29 条，正常监听结果少 8 条；无法确定哪几句未收录、被合并或落在播报监听期间。暂不逐句对齐、不计算 WER。实测窗口内无额外重启或看门狗。

路由有一次 `social.greeting`（hello）和两次 `fallback.knowledge`。未在日志中确认媒体播放、有效灯控或语音退出；本轮退出由长按 U9 触发。27 条播报监听结果峰值右声道最高 18,426，含可辨认的板端话术残片，如 `i w i a'm ready to t`，提示回灌仍存在。

旧模型留板等待用户/ZCode 裁决。

## 现场转写（按采集顺序）

| 采集序号 | 板端 ms | LISTEN_TEXT / ASR_RESULT | 路由 / 播报 | model_us / ASR time_us / 监听结束至转写 ms | peak_l / peak_r |
|---|---:|---|---|---|---|
| 1 | 219773 | hello | social.greeting / greet | 819281 / 897368 / 930 | 2088 / 0 |
| 2 | 226123 | i do' | unclear_gentle | 864254 / 962308 / 1000 | 1984 / 0 |
| 3 | 234843 | i am cary | unclear_gentle | 912555 / 1033524 / 1080 | 2777 / 0 |
| 4 | 243183 | li so my | unclear_gentle | 908350 / 1026532 / 1070 | 2474 / 0 |
| 5 | 252323 | maye of bo | unclear_gentle | 932786 / 1063743 / 1110 | 2098 / 0 |
| 6 | 261163 | doass for | unclear_gentle | 985888 / 1142762 / 1190 | 2244 / 0 |
| 7 | 272573 | s soock | unclear_gentle | 1311535 / 1613712 / 1690 | 2314 / 0 |
| 8 | 280603 | compan | unclear_gentle | 842349 / 931586 / 970 | 2254 / 0 |
| 9 | 287653 | yeh | 未见明确动作 | 811378 / 886526 / 920 | 2545 / 0 |
| 10 | 291543 | no | unclear_gentle | 809576 / 883218 / 910 | 2777 / 0 |
| 11 | 299663 | her on the line | unclear_gentle | 903054 / 1019640 / 1060 | 1967 / 0 |
| 12 | 309463 | why is this gi mo | fallback.knowledge / knowledge | 1009323 / 1175270 / 1230 | 2520 / 0 |
| 13 | 318873 | do bo | fallback.knowledge / knowledge | 886911 / 994914 / 1040 | 2050 / 0 |
| 14 | 328583 | i am solf | unclear_gentle | 878392 / 981500 / 1020 | 1894 / 0 |
| 15 | 337183 | i am jelly | unclear_gentle | 947145 / 1085324 / 1130 | 2212 / 0 |
| 16 | 345833 | the star move | unclear_gentle | 902614 / 1019262 / 1060 | 1820 / 0 |
| 17 | 353603 | herurn on the lot | 未见明确动作 | 901391 / 1016604 / 1060 | 2611 / 0 |
| 18 | 359083 | purning off the li | unclear_gentle | 913565 / 1035230 / 1080 | 2578 / 0 |
| 19 | 366393 | bar | 未见明确动作 | 811326 / 886432 / 920 | 2302 / 0 |
| 20 | 370753 | bar | unclear_gentle | 817896 / 894434 / 930 | 2424 / 0 |
| 21 | 385873 | b | unclear_gentle | 1469556 / 1844945 / 1930 | 2200 / 0 |

## 预登记参考句（乱序轮未完成逐句配对）

| 编号 | 参考原话 | 原始转写 | 路由/动作 | model_us / 端到端 | MIC_LEVELS / 回灌 | 重启/看门狗 |
|---|---|---|---|---|---|---|
| A01 | Hello | 待测 | 待测 | 待测 | 待测 | 待测 |
| A02 | I'm sad | 待测 | 待测 | 待测 | 待测 | 待测 |
| A03 | I'm scared | 待测 | 待测 | 待测 | 待测 | 待测 |
| A04 | Play some music | 待测 | 待测 | 待测 | 待测 | 待测 |
| A05 | Play a story | 待测 | 待测 | 待测 | 待测 | 待测 |
| A06 | Tell me a Christmas story | 待测 | 待测 | 待测 | 待测 | 待测 |
| A07 | Stop | 待测 | 待测 | 待测 | 待测 | 待测 |
| A08 | Continue | 待测 | 待测 | 待测 | 待测 | 待测 |
| A09 | Yes | 待测 | 待测 | 待测 | 待测 | 待测 |
| A10 | No | 待测 | 待测 | 待测 | 待测 | 待测 |
| A11 | Turn on the lights | 待测 | 待测 | 待测 | 待测 | 待测 |
| A12 | Why is the sky blue? | 待测 | 待测 | 待测 | 待测 | 待测 |
| A13 | Tell me more. | 待测 | 待测 | 待测 | 待测 | 待测 |
| C01 | Play some music | 待测 | 待测 | 待测 | 待测 | 待测 |
| C02 | Play a story | 待测 | 待测 | 待测 | 待测 | 待测 |
| C03 | Stop | 待测 | 待测 | 待测 | 待测 | 待测 |
| C04 | Continue | 待测 | 待测 | 待测 | 待测 | 待测 |
| C05 | Yes | 待测 | 待测 | 待测 | 待测 | 待测 |
| C06 | No | 待测 | 待测 | 待测 | 待测 | 待测 |
| C07 | Turn on the lights | 待测 | 待测 | 待测 | 待测 | 待测 |
| C08 | Turn off the lights | 待测 | 待测 | 待测 | 待测 | 待测 |
| C09 | Goodbye | 待测 | 待测 | 待测 | 待测 | 待测 |
| C10 | Hello | 待测 | 待测 | 待测 | 待测 | 待测 |
| D01 | Hello | 待测 | 待测 | 待测 | 待测 | 待测 |
| D02 | How are you? | 待测 | 待测 | 待测 | 待测 | 待测 |
| D03 | I'm sad | 待测 | 待测 | 待测 | 待测 | 待测 |
| D04 | Why is the sky blue? | 待测 | 待测 | 待测 | 待测 | 待测 |
| D05 | Tell me more. | 待测 | 待测 | 待测 | 待测 | 待测 |
| D06 | Goodbye | 待测 | 待测 | 待测 | 待测 | 待测 |

