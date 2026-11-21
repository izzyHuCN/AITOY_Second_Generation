# 当前增量：EN-HOLIDAY-002 对话开关语音提醒

03已按用户现场反馈实现：Talk长按一秒开启先问候再收音，关闭先取消当前任务再告别；原长按规则不变。真实nano预检、11项新检查、16组核心回归和隔离真实nano owner流程通过。新145项冻结前后0差异；001原冻结/机械单/失败和完整143快照保留，不用旧单验证新候选。实际新提示听感待用户重启确认，本次未打开音频设备。

Harness001实际回执已独核：13输出哈希一致、15文件8169812B，五组139/139；确认机械通过，不能推为内容/儿童/S3通过。用户现场日志有13次ASR决策，长篇272段已完成且无failure；参考转写/真人20评分、一小时、听审/S3/实卡仍待验。

证据：transition-20261115/en-holiday-002；当前冻结：english/FROZEN_EN_HOLIDAY_002.json；新报告：english/ENGINEERING_REPORT_002.md。关闭旧窗口后使用原run.ps1命令重启。

---

# 继续二代：EN-HOLIDAY-001

最新用户决定：全部二代工作由既有03会话接管；先读HANDOFF_TO_03_20261115.md。其权限包含二代根文档/transition/Harness与验收组织，旧“03只写english”的分工已被覆盖。02交接后停止推进。

先读AGENTS.md、HANDOVER.md、STATUS.md、transition-20261115/IMPLEMENTATION_ORDER.md与holiday-v1/REVIEW_RESULT.json。不要从中文026A/029/C4或旧Hello Buddy修复重新开始。

用户已批准英文美国6—9岁节日陪伴+故事+完整音乐，双实体功能键与独立电源。03已交付并冻结english，主会话工程独核139/139，143输入未变；4原创故事含272段921.74秒长篇，两首完整配乐192/171.43秒。文本/索引与压缩BGM同卡；两种SKU每包约6.19MB，均nano同声。

电脑入口：

    & 'C:\AITOY_NEW\Second_Generation\english\run.ps1' -Holiday christmas -Log

长按Talk一秒开对话，短按打断播报/提交录音；Music短按开/切、长按停，模式互斥。无需唤醒。-Holiday halloween选另一节日，-Devices查看设备，-Check静音工程检查。不要把旧demo.py当新入口。

尚待实际新UI按键、15分钟有声实播、1小时稳定性、拼接听审、真人20轮（>=18成功、控制停止0错），以及S3/真实TF/电源和充电。静音合成/hash消费、电脑RTF和原先真实预录ASR不能替代这些成绩。不得为了验收改期望/删失败。

Harness仍由用户代转根机械单。实际harness/en-holiday-verify-001/DONE.json现已到，03已读报告但输出清单/日志待独核；不要重复派发或重跑。任务输出归属、禁改算法/期望/输入及禁开音频/烧录边界不变。

旧中文私有归档Release second-generation-zh-20261115-v1已完整远端逐卷/逐文件核验，5341文件4,656,545,507B；新链路已隔离验证不依赖旧中文。删除实际结果以holiday-v1/legacy-cleanup-receipt.json和MIGRATION_RECORD.json为准；恢复看ARCHIVE_LOCATION_AND_RESTORE.md。一代、共享coordination、Next-Lab和原始会话不修改；hardware-review/research保留。
