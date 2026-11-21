# EN-A1-026 变更计划（重复字母 hello 变体修复）

- 日期：2026-11-21
- 类型：对话路由一层的最小正则修复；不改内容、模型、音频、阈值基线
- 基于：EN-A1-025（542 项冻结基线，route_checks=896）
- 用户授权：m06450「批准」

## 目标

1. 修复 2026-11-21 23:15 电脑样品真实语音回归暴露的确定性问题：
   ASR 把 hello 识别成 helllo/helloo 时，对话层没有对应白名单，落入 fallback.unclear。
2. 只修“整句就是问候”的重复字母拼写；不能把 hello there、help、hell、yellow 等命令/普通词吞成问候。
3. 保留 025 冻结基线，不覆盖 018–025 历史文件。
4. 全程不打开麦克风、声卡、串口，不烧录。

## 变更

### 1. english/holiday_dialogue.py

把 _GREETING_VARIANTS 中的 hello|hallo|helo|... 改为：

    (?:hel+o+|hallo|hulo|hullo|hellow|kalo|hiya|heya|ello|allo|howdy)(?: buddy)?

- hel+o+ 覆盖 hello / helllo / helloo / hellllo / helo。
- 仍只做 fullmatch，所以 hello there、help、hell、yellow 不匹配。
- 问候命中后仍返回 social.greeting，与 025 的 damaged-ASR 路径一致。

### 2. english/run.ps1

-Check 改指 026：

- 报告前缀 reports/en-a1-026-<guid>
- verifier transition-20261121/en-a1-026/verification-tools/verify_runtime_026.py

### 3. 026 验证包

1. transition-20261121/en-a1-026/
2. tools/make_freeze_026.py：从 025 复制 542 项，更新 holiday_dialogue.py 与 run.ps1 两个哈希。
3. tools/make_verifier_026.py：在 025 verifier 基础上增加 8 条断言：
   - 正例：helllo、helloo、hellllo、helllo buddy → social.greeting 或 identity.hello；
   - 反例：hello there、help、hell、yellow → 不得命中问候。
4. en_a1_026.patch：HEAD→工作树的二文件合并补丁；git apply --check --reverse 已通过。

## 不变量

- 025 冻结文件、报告、验证器不改；025 保留为历史基线。
- 内容版本仍为 EN-USER-TEST-011；81 首 BGM、61 篇故事、142 个命名媒体不变。
- ASR 声学模型、TTS 模型、音频资源、匹配阈值基线不变。
- 不覆盖 transition-20261120/en-match-018 至 en-match-024 的冻结产物。
- 未打开麦克风/声卡/串口，未烧录，未做 S3/儿童验收。

## 验收

在 C:\AITOY_NEW\Second_Generation 运行：

    english\run.ps1 -Check

预期与实测：

| 项 | 期望 | 实测 |
|---|---|---|
| passed | true | true |
| release | EN-A1-026 | EN-A1-026 |
| content_version | EN-USER-TEST-011 | EN-USER-TEST-011 |
| frozen_inputs | 542 | 542 |
| route_checks | 904 | 904 |
| stories | 61 | 61 |
| named_media | 142 | 142 |
| freeze_sha256 | 固定 | 4dc9978a9040ffa273619e5548810f460e3234a350c4dc0e8f1e35024daf282f |
| devices_opened | false | false |
| en_a1_026_hello_variants | true | true |

报告：english/reports/en-a1-026-9988c87575e3485b996eb5329296b5ef/RESULT.json。

## 风险与未测

- 这是文本拼写修复，不提升声学识别率；如果 ASR 输出完全不是 hello（例如 kalo），仍按 025 既有闭集处理。
- 只做离线路由验证，未重新打开麦克风；真实语音复测由用户按同一张卡做 3 次 hello。
- 未做 S3 实板、20 轮/15 分钟、儿童听审。
