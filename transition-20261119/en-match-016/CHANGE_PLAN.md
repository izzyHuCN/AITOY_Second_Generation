# EN-MATCH-016 变更计划：节日问句的音近容错（不改 ASR 文本）

日期：2026-11-19
基线：EN-MATCH-015（FROZEN_RUNTIME_015.json，565 条）
来源证据：`transition-20261119/software-program/asr-diagnose/report-002/FINDINGS_002.md`
（同一个人相隔约 10 秒说同一句 "what is christmas"：第一次识别成 `what is craz mas` → 走 fallback.knowledge，第二次正确 → christmas.meaning.1）

## 问题
`english/holiday_dialogue.py` 的节日话题只按 `dialogue.json` 的 triggers 字面匹配，末端的
`re.search(r'\bchristmas\b')` 也要求字面拼写。ASR 对专名解码不稳定时，整句没有第二道网，
节日问句直接掉进知识兜底（"I do not know that yet."）。

## 改什么
只改 `english/holiday_dialogue.py`（另加 run.ps1 的报告前缀与验证器路径）：
1. `holiday_word_repair(n)`：字面已含 christmas/halloween 时返回 None。否则对末尾 1–2 个
   （去掉 mean/about/please 等噪声词后的）词计算音素骨架，拼接+压缩重复字母，
   要求长度 ≥4、首/尾字母匹配、与目标骨架 difflib ≥0.75，返回
   `(holiday, 原位替换后的整句)`。**不改写、不回显 ASR 原文**，只用于匹配。
2. 触发词匹配时把修复句加入候选（`match_texts`），`trigger_turns` 同步，命中标
   `holiday_word_repaired=True`。
3. 修复成功但没有触发词命中时：若该节日卡不在卡内 → `card.holiday_missing`；
   若整句不含 play/read/track/song/story/music/bgm/stop/pause/later/tomorrow
   （即确实是"问节日"而不是点播/推迟）→ 直接回答该节日的 meaning 组。

## 不做什么
- 不改 ASR 解码器、不动模型、不加解码期热词偏置（那是 S1-6 第二档）。
- 不改冻结的 013/015 文件与历史哈希；016 以 015 为源只重算两个文件的哈希。
- 不改内容卡、不改 TTS、不改输出电平。

## 为什么这样安全
- `cross`→krss、`crema/crime`→krm、`mass`→mss，压缩后仅 3 字符，被长度 ≥4 挡住；
  `hen`→hn、`hollow`→hllw（尾字母不符）、`music/mask`→msk（首字母不符）也进不来。
- 修复只在"问句/话题"路径生效；点播与推迟请求仍走原来的媒体/澄清路径。

## 验收（可复跑）
1. `english\.venv\Scripts\python.exe transition-20261119\en-match-016\eval\eval_holiday_repair.py`
   → 39/39（16 正例全进对应节日 meaning、23 负例全不进入）。
2. `en-match-015\eval_end_to_end.py --json en-match-016\eval\after_match016.json`
   → 请求 16/23、播错 0、负例误播 0、误确认 0（与 015 相同，未回归）。
3. `python -m unittest checks` → 21 tests OK。
4. `english\run.ps1 -Check` → passed=true、release EN-MATCH-016、frozen_inputs=565、
   en_match_016_holiday_repair=true、confirmation_tier=true、route_checks=823。

## 回滚
`git` 未纳入版本库；回滚 = 用 EN-MATCH-015 的 `FROZEN_RUNTIME_015.json` 逐文件哈希
校验并恢复 `english/holiday_dialogue.py` 与 `english/run.ps1` 两个文件（其余 563 条未变）。
