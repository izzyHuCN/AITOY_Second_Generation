# EN-HOLIDAY-002：开关语音提醒增量

用户在真实试用后明确要求：对话按钮开启/关闭都应有语音；认可长按一秒。继承EN-HOLIDAY-001其他约束，本批不更改模型、按键阈值或检索别名。

TalkLong开启：取消旧任务，实际nano播报Hello! I am ready to chat.，排空后开始收音。TalkLong关闭：先取消当前录放，实际nano播报Goodbye! Talk to you next time.，随后保持关闭。明确语音goodbye复用关闭提示。新的按键操作优先，提示不得复活、重复或自动恢复音乐；短按可中断开启提示转收音。

001的143输入修改前校验并复制baseline-143，原机械单/清单/回执不改。新冻结位于english/FROZEN_EN_HOLIDAY_002.json。145项输入前后不变；11新项、16核心项、新隔离实际nano owner流程通过；独立旧探针回归139项通过（新owner fixture只补齐提示API，原断言不改）。

本次没有打开GUI/麦克风/声卡，提示音听感与实操重启待用户。新freeze与复跑入口不同于旧001机械单，不重派/重跑旧单。所有首失败和现场日志提炼保留，不将静音验证充听审。
