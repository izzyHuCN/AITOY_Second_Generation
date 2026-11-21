# EN-HOLIDAY-VERIFY-001：冻结交付的机械复核

归属：二代。用户代转；Codex独立验收。只读现役合同transition-20261115/IMPLEMENTATION_ORDER.md和holiday-v1/DELIVERY_FREEZE.json。不要恢复旧026/026A/029/C4/030，不继续中文扩库。

## 开始条件

本批已冻结143个输入，DELIVERY_FREEZE.json的SHA-256为c36658dd7ec3a978c1751958aadb5fc29c2784f4f3e162bad45fce90b5c4c05e。主会话同命令预演五组139/139，前后输入0变化；这不是Harness已执行的回执。

必须存在C:\AITOY_NEW\Second_Generation\transition-20261115\holiday-v1\DELIVERY_FREEZE.json；不存在则报告not_frozen并停止，不自行生成或选择测试。冻结后不改源码/数据/脚本/期望/统计口径，不把旧根目录任务单当新指令。

## 唯一可写目录

C:\AITOY_NEW\Second_Generation\harness\en-holiday-verify-001

不写english/、transition/、根状态文件或其他harness目录。不打开麦克风/声卡/GUI、联网、占串口/烧录、重新构建/装依赖、修失败或删除输入。脚本仅冻结输入核对+既定按键/队列/真实nano固定槽/对话检查，不涉及儿童/听审/真人/S3验收。

## 唯一执行命令（PowerShell）

工作目录必须为C:\AITOY_NEW\Second_Generation，执行：

    & 'C:\AITOY_NEW\Second_Generation\english\.venv\Scripts\python.exe' -B -X utf8 'C:\AITOY_NEW\Second_Generation\transition-20261115\holiday-v1\mechanical_verify.py' --out 'C:\AITOY_NEW\Second_Generation\harness\en-holiday-verify-001'

不额外改路径或增加参数；脚本内部已约束输出归属。逐项检查实际exit code；任何失败保留完整日志并停止，不自行重试修复。环境问题不能当成语义突变被检出。

## 交付

机械脚本生成DONE.json、五组命令日志/报告、output-manifest.json（排除自身和DONE，逐文件SHA）。汇报冻结文件数、运行退出码、输入前后哈希差异、真实nano模型身份及未验证项。

即使全过，状态也只为mechanical_complete_pending_review；content_acceptance=pending_codex_review，S3/实卡/儿童体验/15分钟实播/1小时压力均不能据此判通过。不发送消息给其他聊天，不开启下一批任务。
