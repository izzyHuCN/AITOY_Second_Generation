# QA 3 轮 overlay（2026-12-06）

把 014 `common/qa` 的 16 个高频主题从 1 轮扩成 3 轮，并新增 3 个主题（天气穿衣、呼吸水汽、萤火虫），共 63 主题 / 195 问。**不改 014 原包**；只覆盖一个 `index.json`。

## 文件

- `common/qa/index.json`：26,036 B，SHA-256 `28a6a42b722ba51f6d643f24b9f2f0885c220edaed68556aeadde485ca6e0f14`
- `make_qa_overlay.py`：生成脚本；输入为 014 原 `index.json` + 答案文件。

## 覆盖的主题

原有 16 个扩成 3 轮：
identity.name / human / robot / home；
everyday.day / weather / school / play；
feelings.sad / scared / happy；
space.sun / moon / mars；
animals.bee / penguin。

新增 3 个主题（自带 3 轮，不需要答案文件）：
everyday.clothing（天气穿衣）、science.breath（呼吸水汽）、animals.firefly（萤火虫）。

原有主题的 turn 1 是原答案文件内容，turn 2–3 是 overlay 新增。其余 44 个原主题保持 1 轮。

## 应用方法

1. 备份 014 卡上的 `common/qa/index.json`（例如改名为 `index.json.orig`）。
2. 把本目录的 `common/qa/index.json` 复制到卡的 `common/qa/index.json`。
3. 不要动 `common/qa/answers/`；overlay 的路径仍指向原答案文件。
4. 板端 app 需为 `m31_full_mixed5500_dialogue_qa_common.bin`（SHA `70e6e0ef...`）或更新版本。

## 验证脚本（板端/主机文本层）

- 问 “What is the Moon?” → 第 1 轮；
- 说 “tell me more” → 第 2 轮；
- 再说 “tell me more” → 第 3 轮；
- 再说 “tell me more” → 应自然收尾，不循环；
- 问 “What should I wear if it snows?” → 第 1 轮；再说 “tell me more” → 第 2 轮；
- 问 “Why does my breath look like smoke outside?” → 第 1 轮；再说 “tell me more” → 第 2 轮；
- 问 “How do fireflies glow?” → 第 1 轮；再说 “tell me more” → 第 2 轮；
- 问一个无关问题 → 新主题，旧 QA 状态清除；
- 120 秒不说话 → 旧 QA 状态过期。

## 限制

- 19 个主题有 3 轮（16 个原有 + 3 个新增）；44 个原主题仍是 1 轮。
- 匹配是精确 + 唯一两词重叠，未见改述仍可能 miss。
- 未上板实测；这是候选内容，不是验收通过。
