# A1a 隔离验证记录

日期：2026-11-21
状态：通过；未改动 english/，未打开麦克风/串口/烧录，未改模型。

## 1. 产物

| 项 | 值 |
|---|---|
| 补丁 | transition-20261121/a1-grammar-001/a1_grammar.patch |
| 补丁大小 | 9,954 B |
| 补丁 SHA256 | 0D7FB839C843A9EA0EFCC479E158D7A73B3445B8F4E367F1B8171CBCDAD4C91E |
| 验证结果 | transition-20261121/a1-grammar-001/work/a1_verify.json |
| 验证结果 SHA256 | AD1EA6C12CF33847C6B0ED7B7842B293173C9FB2198E808D5D0E92B058D5BE9B |

## 2. 编译

命令：

    & C:\AITOY_NEW\Second_Generation\english\.venv\Scripts\python.exe -m py_compile work\new\english\hotword_spot.py work\new\english\holiday_dialogue.py work\new\english\router.py work\new\english\media_names.py

结果：COMPILE_OK。

## 3. 验证脚本

命令：

    & C:\AITOY_NEW\Second_Generation\english\.venv\Scripts\python.exe verification-tools\verify_a1_grammar.py --output work\a1_verify.json

结果：

    {"passed": true, "checks": 44}

覆盖内容见 A1_GRAMMAR_PLAN.md 第 5 节。脚本不 import engines，不打开音频设备；JSON 内 devices_opened=false。

## 4. 补丁可应用性

在 work/apply-test 建立隔离 git 副本，复制四个原始文件，执行：

    git config core.autocrlf false
    git apply -p1 ../../a1_grammar.patch

四个文件与 work/new/english 的 SHA256 逐项一致，结果 PATCH_APPLIES_AND_MATCHES。

注意：如果 Windows Git 的 core.autocrlf=true，应用后行尾会变 CRLF；Python 语义不变，但做哈希比对前要先关 autocrlf 或按内容归一化比较。

## 5. 原版/补丁路由对照

47 条输入分别跑原版和补丁版，逐条比较 decision/answer_id/text/action。只出现预期差异：

- what can you do → social.capabilities，文案更新。
- thank you / thank you buddy → identity.thanks，不再误确认 Rock with You。
- good night / see you / bye bye → control.sleep。
- w christmas → christmas.meaning.1。
- 新增社交句 → social.greeting。
- hello tell me a story 的故事选择不同，是 RNG 差异，action 仍为 story，未被问候吞掉。

其余媒体、节日、算术、控制、情绪路径不变。

## 6. 未验证/边界

- 没有在 S3 上测 48 标题/256 数字回退的真实耗时、内存、发热；上面只是 PC 预算。
- 没有 1000 篇实卡，无法验证 1000 标题的召回率；只验证了声学调用上限 ≤49。
- stary w、track aeion、track a tin 的声学救援依赖真实 logits；本次只验证了路由层不误确认，未重放全部录音。
- 未跑 024 的完整 -Check 对补丁版；因为 024 冻结哈希必然变化，正式落地要新建 EN-A1-025 并生成 025 freeze。

## 7. 024 基线未动

四个原始文件与 FROZEN_RUNTIME_024.json 的 SHA256 逐项一致：

- english/hotword_spot.py cd879278...e031e
- english/holiday_dialogue.py d3881179...c591bf
- english/router.py 8c06e79d...e084c950
- english/media_names.py bb643f58...0b56b

所以本轮没有破坏 024 冻结；补丁只存在于 transition-20261121/a1-grammar-001 下。

## 8. 结论

A1a 可以在用户批准后应用为 EN-A1-025 的候选补丁；应用前先备份四个文件，应用后按 A1_GRAMMAR_PLAN.md 第 6 节建 025 验证批次。