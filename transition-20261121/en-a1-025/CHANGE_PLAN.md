# EN-A1-025 变更计划（A1 语法约束 + 基本对话 + good night）

- 日期：2026-11-21
- 类型：运行时语言层与对话路由改动；不改内容、模型、音频、阈值基线
- 基于：EN-MATCH-024（542 项冻结基线）
- 用户授权：m06045「1、可以先应用，做好备份就好…… 2、改 3、明白，先不关心任何硬件的问题……这段时间内专注软件就好」

## 目标

1. 把 A1 受限语法/域内词表补丁应用到现役 english/：
   - 基本对话不再把 hello 一类问候全丢给 fallback.unclear。
   - 标题/数字候选有界化，避免自由 CTC 转写后整目录重评分。
   - 数字词覆盖 1–1000，支持现有故事/曲目编号范围。
   - 修复受损节日词与 thank you 被误当歌曲名的问题。
2. good night 先回答再关机，不再只说通用 Goodbye! Talk to you next time.
3. 保留 024 历史基线，不覆盖 018–024 冻结文件。
4. 全程不打开麦克风、声卡、串口，不烧录。

## 变更

### 1. A1 语法约束（a1-grammar-001 补丁）

1. english/hotword_spot.py
   - TITLE_CANDIDATE_LIMIT=48、TITLE_PREFILTER_MIN_TEXT=.35：标题先做文本预筛，再只对前 48 个候选做声学打分。
   - ACOUSTIC_NUMBER_MAX_CANDIDATES=256：声学数字回退只扫前 256 个数字候选。
   - number_word 支持 1–1000。
2. english/holiday_dialogue.py
   - 新增 i love you / i like you / do you love me / can you sing 等闭集社交回复。
   - 新增 hiya / heya / ello / allo / howdy 等问候变体。
   - what can you do → social.capabilities。
   - thank you / thanks / thank you buddy → identity.thanks，不再误命中 Rock with You。
   - 修复 w/wot/wha/what + christmas/halloween 一类受损节日词。
3. english/router.py
   - SLEEP 增加 bye bye / see you / good night / goodnight / night night / good nite。
   - fallback 文案改为提示故事、歌曲、节日。
4. english/media_names.py
   - _word_number 支持 1–1000。

### 2. good night 专用关闭

1. english/holiday_dialogue.py
   - 新增 _GOODNIGHT = {'good night','goodnight','night night','good nite'}。
   - 两个 if base.action in ('stop','sleep') 分支：先清理上下文，再构造结果；仅当 base.action == 'sleep' 且命中 _GOODNIGHT 时加 goodnight=True；普通 stop/goodbye 不受影响。
2. english/router.py
   - SLEEP 增加 night night、good nite。
3. english/holiday_runtime.py
   - 新增 _goodnight_notice(self, g)：在 mode='closing' 下播放 Good night! Sleep well.，完成后 talk=False; mode='idle'; context.clear()。
   - _listen 的 goodbye 分支：decision.get('goodnight') 时走 _goodnight_notice；否则仍走通用 handle('Goodbye')。
   - 短按取消时发出 goodnight_notice_cancelled，恢复 listening，不关机。

### 3. 025 验证包

1. 新增 transition-20261121/en-a1-025/。
2. tools/make_freeze_025.py：从 024 复制 542 项，更新 6 个运行时文件哈希，写入 release、supersedes、A1 与 goodnight 说明。
3. tools/make_verifier_025.py：在 024 verifier 基础上增加 33 条 A1 断言与 en_a1_025_basic_conversation / en_a1_025_grammar_bounds / en_a1_025_goodnight 三个 flag；静态检查 _goodnight_notice、decision.get('goodnight') 与文案。
4. english/run.ps1:18-20：-Check 改指 verify_runtime_025.py，报告前缀 reports/en-a1-025-<guid>。
5. en_a1_025.patch：HEAD→工作树的 6 文件合并补丁，便于审阅与回滚；git apply --check --reverse 已通过。

## 不变量

- 024 冻结文件、报告、验证器不改；024 保留为历史基线。
- 内容版本仍为 EN-USER-TEST-011；81 首 BGM、61 篇故事、142 个命名媒体不变。
- ASR 声学模型、TTS 模型、音频资源、匹配阈值基线不变；A1 只改候选上限、文本预筛与闭集文案。
- 不覆盖 transition-20261120/en-match-018 至 en-match-024 的冻结产物。
- 未打开麦克风/声卡/串口，未烧录，未做 S3/儿童验收。

## 验收

在 C:\AITOY_NEW\Second_Generation 运行：

    english\run.ps1 -Check

预期与实测：

| 项 | 期望 | 实测 |
|---|---|---|
| passed | true | true |
| release | EN-A1-025 | EN-A1-025 |
| content_version | EN-USER-TEST-011 | EN-USER-TEST-011 |
| frozen_inputs | 542 | 542 |
| route_checks | 896 | 896 |
| stories | 61 | 61 |
| named_media | 142 | 142 |
| freeze_sha256 | 固定 | a5adf0f84a24487033ac88fd2f6eb2d0073374c89400927699a23fd8858fe4b7 |
| devices_opened | false | false |
| A1 flags | 全 true | 全 true |

报告：english/reports/en-a1-025-2ddd9db043914959ba3cbbe01520b043/RESULT.json。

## 风险与未测

- A1 只提升“转写文本→意图/媒体名”的命中率，不提升声学识别率；用户自报的 ASR 识别率低仍需 A2 微调/域内偏置/更强模型解决。
- 48/256 是有界近似，未在 S3 上测耗时、内存与发热。
- good night 文案运行时合成，首句延迟未在真机测；短按取消只做了假 pipeline 状态测试。
- 未做真人 20 轮、15 分钟实播、儿童听审。
