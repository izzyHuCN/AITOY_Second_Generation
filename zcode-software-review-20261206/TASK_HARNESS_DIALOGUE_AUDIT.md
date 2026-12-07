# TASK HARNESS：对话/内容体系只读审计

> 用户已把软件主线切到“从头审视整个软件体系”；BGM/故事冻结。本任务只读，不占串口、不写 TF、不改固件/014/生产源码。
> 唯一输出：`C:\AITOY_NEW\Second_Generation\zcode-software-review-20261206\harness-dialogue-audit\`

## 输入

1. `zcode-legacy-board/PRODUCT_EXPERIENCE_SPEC.md`（最终体验）
2. `PRODUCT_CONSTRAINTS.md`
3. 014 内容包 `production_library/user-test-014/`
4. 现役 PC/板端对话代码（只读）：`english/holiday_runtime.py`、`english/holiday_dialogue.py`、`m31_router.c`、`m31_holiday.c`、`m31_content.c`、`m31_media.c`

## 要回答

### A. 对话状态机

- 3–6 轮上下文：topic/intent/entity/pending_confirmation/turn_count 是否保留？
- 情绪陪伴：能否接住并追问 3–6 轮？有没有说教/重复？
- 游戏/解谜：是否有轮次、答案、提示、结束状态？还是固定句？
- 科普：16 条 + 46 追问是否真能同主题续讲？会不会换题？
- 节日问答：圣诞/万圣自然改述覆盖如何？未见措辞会怎样？

### B. 媒体点播

- 编号/标题/作者/歌手：精确/近似/多候选/残句。
- 不默认第 1 项；听不清读候选；作者多项随机。
- 否定/取消/切换/暂停；pending 是否跨回合泄漏。

### C. 播放中控制

- Stop/Pause、Continue、Bye bye/Goodbye、开/关灯/色/效。
- 正例 + 反例：歌词、旁白、否定、背景中文、陈述/问句/引述。
- 不能误停/误播/误退出/误切灯。

### D. 失败与边界

- 听不清/没覆盖：是否礼貌、简短、自然？是否催促循环？
- 背景中文/无关英文：是否编造具体答案？
- 2/5 分钟：2 分钟语音+红灯短闪、5 分钟休眠、按键唤醒。

## 交付

写入 `harness-dialogue-audit/`：

- `GAP_REPORT.md`：逐项“已实现/部分/缺失”+ 证据（文件/行/行为）。
- `INTENT_MATRIX.md`：意图、触发、必需实体、允许动作、禁止动作。
- `DIALOGUE_SCRIPTS.md`：6 组 3–6 轮脚本（情绪/游戏/解谜/科普/节日/媒体）。
- `PARAPHRASES.md`：20 条未见英文改述（不能是刚测过的原句）。
- `NEGATIVE_CASES.md`：歌词/旁白/否定/背景中文/引述灯控等反例。
- `ACCEPTANCE.md`：按规格第 10 节整理，标出主机/板端/真人儿童。
- `HASHES.json`：输入/输出哈希。

## 边界

- 不占串口、不烧录、不写 TF、不改 014/固件/生产源码。
- 不新采集儿童音频、不上传。
- 不用固定句/特判原句当对话能力；不把主机结果当板端通过。
