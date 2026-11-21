最新用户方向：正式库全部改经典，故事/BGM各20%节日80%普通；未来烧录可选已验证预设音色。首批30+30及14源本已冻结成Harness文本单，尚未宣称入库/多音色固件完成。看STATUS.md与transition-20261116/en-library-001；下文旧阶段记录保留。

当前EN-HOLIDAY-004：用户授权0.6秒已实现并经Harness机械复核；实际鼠标手感待重启。归档续跑提醒已过期，今天远端五资产身份/digest一致，无重复资产操作。对话范围见research/voice-content-20261116/当前对话能力范围.md；下文旧阶段说明保留。

当前增量EN-HOLIDAY-003：002语音提醒已获用户实际确认；保持1000ms，新增进度和可松开提示，后台日志/控制避免拖慢界面。实际鼠标手感待重启，当前150冻结输入不变。以STATUS.md和english/ENGINEERING_REPORT_003.md为准；下文旧阶段记录保留。

# 二代：英文节日陪伴与故事玩偶

当前增量为EN-HOLIDAY-002：对话长按开关均有真实nano语音提醒，长按一秒不变。新提示听感待用户重启确认；原001冻结和Harness回执按历史保留。详见[002工程报告](english/ENGINEERING_REPORT_002.md)。

现任负责会话：03_二代玩偶：纯端侧 AI 对话。用户已要求全部工作转交03，含二代根文档/transition/Harness/验收组织；02交接后停止推进。[完整交接](HANDOFF_TO_03_20261115.md)。

2026-11-15用户批准并要求实施新策略。美国6—9岁，完全离线：ESP32-S3 + BabyTalk英文ASR + TF文本检索/短期状态 + nano TTS，另外播放TF完整压缩音乐。
当前目标：按键开对话、圣诞/万圣三四轮交流、故事点名/随机/换篇、可取消长篇分段TTS。保留少量基础常识/算术/陪伴，不再扩通用大库；Hello Buddy退出首版必过项，原真人失败记录保留。

- [唯一现役合同](transition-20261115/IMPLEMENTATION_ORDER.md)
- [交接与归属](HANDOVER.md)
- [实际状态](STATUS.md)
- [复用经验](transition-20261115/LESSONS_REUSED.md)

03已交付并冻结english/；主会话独立工程复核通过（5组139/139、143冻结输入前后0变化），内容仍draft，实播/真人/S3未接受。Harness仍由用户代转；harness/en-holiday-verify-001/DONE.json已到，输出清单和日志待03独立核验，不重复派发或重跑。

电脑入口（双按钮，无需Hello Buddy）：

    & 'C:\AITOY_NEW\Second_Generation\english\run.ps1' -Holiday christmas -Log

万圣版本使用参数 -Holiday halloween。操作与设备选择见[运行说明](english/README.md)，独立结论见[REVIEW_RESULT.json](transition-20261115/holiday-v1/REVIEW_RESULT.json)。
TF最低4GB、兼容8/16GB；音乐音频和故事文本同存，不存整篇PCM、不凑GB。首版两节日同用en_us_e12nano，换真实音色另验。
旧中文归档已完整远端核验（5,341文件、4,656,545,507B）；新版隔离运行通过后，本地旧库/实现/预览/可重建环境及临时归档已清理，定位与校验证据保留。删除后新版再次通过隔离检查。电脑、实卡、旧S3板、新CI板、电源/充电分别记录；新板S3完整音频链路尚无通过证据。
