# 现役基线：已完成 29 条成人替代测试

## 完整基线（用作 A/B，早先分段测试保留在下方）

用户确认按顺序完整朗读。原始日志第 695 行从长按 U9 开启对话，到第 1511 行对话退出，刚好有 29 条正常监听转写，按登记顺序对应。A01–A13 为儿童目标句的成人替代，C01–C10 为命令，D01–D06 为连续对话。没有儿童真人或录音。完整轮只把正常监听计入转写评分，播报时的 ASR 另留在原始日志。无新增重启、看门狗或 PCM 文件记录。

A 组 1/13 条完全一致，WER 90.63%（29/32）。
C 组 3/10 条完全一致，WER 95.00%（19/20）。
D 组 0/6 条完全一致，WER 80.00%（12/15）。

| 编号 | 参考原话 | LISTEN_TEXT / ASR_RESULT | 路由 / 播报 | model_us / ASR time_us / 监听结束至转写 ms | peak_l / peak_r |
|---|---|---|---|---|---|
| A01 | Hello | helo | social.greeting / greet | 584344 / 661709 / 690 | 2158 / 0 |
| A02 | I'm sad | i am there | unclear_gentle | 654535 / 762516 / 800 | 2085 / 0 |
| A03 | I'm scared | ion gary | unclear_gentle | 670157 / 786090 / 830 | 1982 / 0 |
| A04 | Play some music | nay thou m | unclear_gentle | 774715 / 940728 / 990 | 2013 / 0 |
| A05 | Play a story | ma's f | unclear_gentle | 663705 / 775253 / 810 | 2494 / 0 |
| A06 | Tell me a Christmas story | how pre fr | fallback.knowledge / knowledge | 774718 / 940709 / 990 | 1787 / 0 |
| A07 | Stop | do | unclear_gentle | 551774 / 614593 / 640 | 1912 / 0 |
| A08 | Continue | how he | fallback.knowledge / knowledge | 627485 / 723943 / 760 | 1575 / 0 |
| A09 | Yes | ye | unclear_gentle | 589475 / 669873 / 700 | 3762 / 0 |
| A10 | No | no | 未见相应动作 | 579092 / 654218 / 680 | 2922 / 0 |
| A11 | Turn on the lights | h on the lie | unclear_gentle | 676827 / 796403 / 840 | 2685 / 0 |
| A12 | Why is the sky blue? | wise the sy r | unclear_gentle | 784489 / 955476 / 1010 | 2065 / 0 |
| A13 | Tell me more. | how more | fallback.knowledge / knowledge | 627625 / 724103 / 760 | 2292 / 0 |
| C01 | Play some music | l th a mo | unclear_gentle | 674992 / 793165 / 830 | 2008 / 0 |
| C02 | Play a story | may and soly | unclear_gentle | 665547 / 779347 / 820 | 1814 / 0 |
| C03 | Stop | l w | unclear_gentle | 1523199 / 2029135 / 2150 | 1879 / 0 |
| C04 | Continue | have he | 未见相应动作 | 618522 / 712067 / 750 | 1952 / 0 |
| C05 | Yes | yes | unclear_gentle | 565873 / 635273 / 660 | 3168 / 0 |
| C06 | No | no | 未见相应动作 | 579108 / 654216 / 680 | 3027 / 0 |
| C07 | Turn on the lights | her of the livee | unclear_gentle | 703951 / 837092 / 880 | 2354 / 0 |
| C08 | Turn off the lights | of the lie | unclear_gentle | 697685 / 826632 / 870 | 2069 / 0 |
| C09 | Goodbye | with thy | 未见相应动作 | 627664 / 723411 / 760 | 2773 / 0 |
| C10 | Hello | hello | social.greeting / greet | 585753 / 662422 / 690 | 2533 / 0 |
| D01 | Hello | halo | social.greeting / greet | 592237 / 674193 / 700 | 2531 / 0 |
| D02 | How are you? | hoan | unclear_gentle | 618867 / 712436 / 750 | 2150 / 0 |
| D03 | I'm sad | i am sa | unclear_gentle | 659079 / 769242 / 810 | 2070 / 0 |
| D04 | Why is the sky blue? | why is the sky r | fallback.knowledge / knowledge | 825020 / 1011115 / 1070 | 2314 / 0 |
| D05 | Tell me more. | hl more | social.greeting / greet | 625383 / 720400 / 750 | 1774 / 0 |
| D06 | Goodbye | good by | control.sleep / bye / source=key_long talk=0 ev=0 | 591703 / 672750 / 700 | 2266 / 0 |

## 早先分段测试

用户确认本轮先用成人替代，不能算儿童实板测试。1 米、正常音量；A/B 使用同人、同房间、同句集。

沙箱内首次打开 COM11 返回系统错误 5；用户指出应沙箱外执行，沙箱外已成功连接。未因该错误复位或烧录。用户随后按提示短按 RESET。

本轮原始日志：`baseline_current-20261206-133242.serial.log`，接收时间记录：同名前缀 `.events.jsonl`。本轮启动实际显示：现役 SHA256=bdb6be064984b86af7c7ead182b2852420edaae252733264cd76f81bad0f8d47；asr_model @0x310000、大小 0x600000；READY sd=1 psram=4291656 internal=172523。PSRAM 测试 OK，codec open OK，目录 1650 项。存在 I2C pull-up 通用警告，未因此判硬故障。提示语预热日志不算用户说话或已播放回复。

以下为先前单独朗读的 A01–A13，保留用于查看同一句在不同轮次的表现。

第一组用户报告三句中仅第一句听到正确回应，后两句没有被识别。该窗口出现四条正常监听转写，无法按顺序强行对应三句。唯一问候路由为 `hallo` → `social.greeting`，其余三条触发 `unclear_gentle`。按键开启/退出和播报中的监听分开统计。等待可对应证据再计算 WER。

| 板端时间 ms | LISTEN_TEXT / ASR_RESULT | 路由 / 动作 | model_us / ASR time_us / LISTEN_END → LISTEN_TEXT ms | MIC_LEVELS peak_l / peak_r |
|---|---|---|---|---|
| 94123 | hello i am there | 播报 unclear_gentle | 830191 / 1019965 / 1080 | 2674 / 0 |
| 103363 | i am here | 播报 unclear_gentle | 733757 / 882082 / 930 | 1984 / 0 |
| 111423 | im said | 播报 unclear_gentle | 681792 / 803441 / 840 | 2122 / 0 |
| 119193 | hallo | social.greeting，播报 greet | 585833 / 663234 / 690 | 1901 / 0 |

本窗口播报期间另有多条 ASR 结果，右声道峰值 17,323–18,426，含 `for i lve` 等重复转写，疑似 TTS 回灌。原始日志第 190–356 行，无额外重启/看门狗记录；无 PCM 文件。

第二组用户确认按登记顺序说完 A04–A13，按正常监听的 10 条转写顺序匹配。表中时延依次为模型微秒、ASR 结果记录的总微秒、从 LISTEN_END 到 LISTEN_TEXT 的毫秒。没有外部计时，无法量化说完到听到回复的时延。播报监听另见原始日志，含 `please say yes now` 和 `i do not know that yet` 等板端话术的转写。正常监听十条 peak_r 均为 0。

| 编号 | 参考原话 | 原始转写 | 路由/动作 | model_us / ASR time_us / 监听结束至转写 ms | MIC_LEVELS / 回灌 | 重启/看门狗 |
|---|---|---|---|---|---|---|
| A01 | Hello | 一对一待确认 | 用户听感成功；日志有一次问候路由 | 见上表 | 见上表 | 窗口内未见 |
| A02 | I'm sad | 一对一待确认 | 用户报告未识别出原话 | 见上表 | 见上表 | 窗口内未见 |
| A03 | I'm scared | 一对一待确认 | 用户报告未识别出原话 | 见上表 | 见上表 | 窗口内未见 |
| A04 | Play some music | lay th on mus | 候选确认 White Christmas | 687740 / 812967 / 850 | 2686 / 0 | 窗口内未见 |
| A05 | Play a story | re as stary | 候选确认 The Fir Tree | 722236 / 864084 / 910 | 2433 / 0 | 窗口内未见 |
| A06 | Tell me a Christmas story | howy of pres of sooy | unclear_gentle | 850458 / 1048984 / 1110 | 1751 / 0 | 窗口内未见 |
| A07 | Stop | th | unclear_gentle | 585480 / 662076 / 690 | 2966 / 0 | 窗口内未见 |
| A08 | Continue | have he | unclear_gentle | 647796 / 752186 / 790 | 1878 / 0 | 窗口内未见 |
| A09 | Yes | ye | 未见执行确认 | 565774 / 635067 / 660 | 2871 / 0 | 窗口内未见 |
| A10 | No | no | 未见执行取消；播报 unclear_gentle | 585594 / 662215 / 690 | 2403 / 0 | 窗口内未见 |
| A11 | Turn on the lights | h on the lie | 灯控候选分值未过；unclear_gentle | 691359 / 817916 / 860 | 2199 / 0 | 窗口内未见 |
| A12 | Why is the sky blue? | why the sky gw | fallback.knowledge | 827850 / 1015390 / 1070 | 2451 / 0 | 窗口内未见 |
| A13 | Tell me more. | how more | fallback.knowledge | 654676 / 762668 / 800 | 1795 / 0 | 窗口内未见 |

