# ASR 诊断报告 002 — 2026-11-19 22:28–22:33 真人一轮（EN-MATCH-015 上线后首测）

来源：`english/output/asr-captures/bae5b5400d3241e2aa006cf7d64d34c9`，8 段录音（4 组"请求 + yes"），
事件日志 `english/output/holiday-live-events.jsonl`。全程本机、未使用云。

## 1. 结论速览

| 层 | 结果 |
|---|---|
| 声学 | **健康**：说话电平 −26.2～−27.2 dBFS，SNR 64.5～72.4 dB，首静音 240–280 ms，尾静音 860–1160 ms，无削波，RTF 0.06–0.07 |
| ASR 文本 | **不稳定**：4 条请求 3 条拼坏；同一人相隔 10 秒说同一句 "what is christmas"，第一次 "what is craz mas"、第二次完全正确 |
| 决策层 | **安全网 3/3 生效**：三条拼坏的请求都被正确识别为"确认"，提议对象全部正确（M043 / S002 / S001），yes 后正确播放；**0 次播错** |
| 缺口 | `what is craz mas` 落进 `fallback.knowledge`（"I do not know that yet."），第二次才命中 `christmas.meaning.1` |

## 2. 逐条

| # | 实际听到 | 用户原话 | 决策 | 结果 |
|---|---|---|---|---|
| 1 | `helo play homtell caliifonnia` | play hotel california | `media.name_confirmation` → M043 Hotel California | yes → `media.confirmed` → 播放 ✅ |
| 2 | `playa leo match grow` | play the little match girl | `media.name_confirmation` → S002 The Little Match Girl | yes → 播放 ✅ |
| 3 | `clay fair tree` | play a fair tree | `media.name_confirmation` → S001 The Fir Tree | yes → 播放 ✅ |
| 4 | `what is craz mas` | what is christmas | `fallback.knowledge` | 答"我不知道" ❌ |
| 5 | `what is christmas` | 再说一遍 | `christmas.meaning.1` | 正确 ✅ |

"yes" 四段全部被正确转写（其中两段被 `classify` 标 `short`，但转写无碍）。

## 3. 归因

1. **不是麦克风/房间问题**：SNR 与电平都远高于阈值，端点（240 ms / ~1 s）在合同范围内，RTF 0.07 意味着算力不是瓶颈。
2. **不是匹配层问题**：三条请求即使是 `homtell caliifonnia` / `leo match grow` / `clay fair tree` 这样的转写，新打分仍给出**唯一且正确**的候选（句尾窗口 + 音素骨架起作用）。
3. **是 ASR 词汇不确定性**：Christmas / California 这类训练集外专名在 CTC 贪心解码下被切成音近的常见词组合；同一句话重说一次就对了 → **解码期缺少偏置**。
4. **节日问句最脆弱**：`holiday_dialogue.py:217` 用 `re.search(r'\bchristmas\b')` 判定节日，必须字面命中；"craz mas" 直接落空 → 走兜底。点播有确认网兜着，节日问句**没有**第二道网。

## 4. 对下一批的输入

- **B（小，同批可做）**：节日问句的音近容错——把 `christmas/halloween` 的判定从字面匹配扩成"字面 或 音素键近似"，只在 `what is/does …`、`tell me about …` 这类问句框架内生效，避免误触发；预期把 #4 变成 `christmas.meaning.1`。
- **C（大，独立批次）**：解码期热词偏置（M001–M081 + 1..100 + 标题），要改 native C 解码路径并做真实模型回归。
- **D（测试，无代码）**：20 轮 / 15 分钟连续对话稳定性，验证确认网在长时运行下的状态机与内存。
