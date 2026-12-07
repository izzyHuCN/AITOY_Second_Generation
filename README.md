**2026-12-05 研发入口。** 先读 [二代产品总纲](PRODUCT_CONSTRAINTS.md)，再看 [交接](HANDOVER.md) 和 [当前状态](STATUS.md)。下文为历史记录。

2026-11-18 最新：用户确定总1000故事＋240BGM。新增939候选、23个来源、4组下载提取任务与30项输入冻结见 transition-20261117/en-library-1000。用户转发既有二代 Harness，草稿正文及回执待收。BGM新增159首由用户收集。EN-ASR-013 已修识别失败后主题回退，普通入口沿用011内容和现有识别器，ASR新解码仍实验。用户报告最新识别约十句成功一句，暂停要求做连续对话体验测试。详见STATUS。

最新011语音路由修复版已激活，保持81首BGM／61全文故事、8项用户裁剪和M031临时现场版。`First story`／`Story one`播目录第1篇，`First song`／`Track one`播第1首；近似名字先确认，候选用first choice区分目录编号。修复了ASR已识别对却未点播的问题，模型未换、不宣称真人ASR已改善。关闭旧窗口后用`english/run.ps1 -Holiday christmas -Log`，可显式加`-SaveASRSamples`本地保存短诊断录音（默认不存、不上传）。[011试用说明](production_library/user-test-011/试用说明.md)、[最新状态](STATUS.md)。562冻结／最终无设备检查通过；旧010及原始备份保留。以下均为历史记录。

历史010完整电脑测试版已激活：81首BGM＋61篇全文故事，8项用户指定裁剪、M031临时现场版恢复、统一音量、142英文名字点播和下拉／顺序按钮均已整合。先关闭旧窗口，再用`english/run.ps1 -Holiday christmas -Log`，万圣改halloween；窗口应显示EN-USER-TEST-010。[试用说明](production_library/user-test-010/试用说明.md)、[81首音乐试听](production_library/user-test-010/音乐试听.html)、[最新状态](STATUS.md)。新`-Check`558冻结／81完整PCM／全文索引及真实native边界检查已通过，当前未自动开设备，真人听审与S3另测。桌面bgm另有完整原件备份，可清理桌面重复副本但本轮未删，项目内原格式备份保留。以下均为历史记录，不覆盖本段。

历史关机暂停：当前已按用户关机要求暂停，先读[续接断点](transition-20261116/en-library-005/SHUTDOWN_CHECKPOINT.json)和STATUS。61正文及20,730段原生预检已完成，完整流水线复核48/61，余13续跑；后台已停止。005全库候选未最终冻结／交付，旧257有预期源码差异，旧-Check暂不适用005。音乐由用户自收剩余78，不重复搜集。下一次明确继续后恢复，以下是历史记录。

历史试用[EN-USER-TEST-004说明](production_library/user-test-004/试用说明.md)：5故事文本含约23分钟《丑小鸭》＋2音乐。已修复现场破损ASR请求进入知识兜底的问题，采用确认后播放；新增目录直接点播，单独验证真实故事流水线。257新冻结／旧回归通过，未重新做真人ASR或有声长播。61篇正文候选全部备好但未全部可播；音乐仍缺78实文件，完整清单未完成。新Harness全量任务单在transition-20261116/en-story-004，UI派发工具路径故障未发送，需用户代转。硬件约定不变，先读STATUS；下文历史保留。

历史硬件说明已交付：[Word文档](transition-20261116/hardware-content-003/二代硬件对接说明.docx)。故事继续文本分段、板端真实TTS／下一段预加载，BGM音频，双节日共用资源。电池内置不可拆卸、仅Type-C充电，具体型号及电路待用户／硬件讨论；旧三节电池不继承。[共用小范围试用](production_library/user-test-003/试用说明.md)含4短经典文本＋1完整音乐，依赖当前english环境，非整批库或15分钟经典长篇验收；尚未自动播放。先读STATUS了解002实际回执及未完成项，以下是历史记录。

历史EN-PROTOTYPE-001：内部样品不再等待商业签署才做技术接入。4篇经典英文简写和2首实际完整音乐已装独立卡，204冻结/真实nano/三槽完整解码/旧行为回归通过；默认旧夹具保留，未开音频设备。M055含粗口仅成人内部工程输入，全部未作儿童听审。操作和新79曲Harness任务见[样品进展与操作](transition-20261116/en-prototype-001/样品进展与操作.md)。当前4个源码/入口文件相对004预期改变，旧冻结原样保存；下文保留历史记录。

历史EN-LIBRARY-002：最终库节日约10%，不按批凑。第二批31故事含8中国候选、44新曲，新增/更正请求全部入表；详见STATUS和第二批清单。新Harness单待用户代转，未宣称作品/录音已入卡或获授权。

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
