# MiniMax H · DeepSeek V4.1 · 跨领域科普问答

先读同目录 [共用约定](共用约定.md)，严格执行其中的路径、安全和回执要求。你的唯一可写工作区为 `C:/AITOY_NEW/Second_Generation/transition-20261208/en-asr-target/specialized-asr/core-rebuild/真人定向采集/093/H/`。先确认根目录和 092 基线可访问，再自行创建工作区。交付前把脚本及关键结果放入自己 export、ready 或 merged 子目录之一。只做本单。

只在 H/ 工作。读 092/content/combined.csv、092/word_coverage.csv、092/content/自审.md。先列常用词、旧题缺口和独立可观察现象，再写 600 条科普候选，每 50 条落盘复核。至少 20 个子领域，重点厨房变化、玩具、运动、材料、声音、光、磁、电、植物、动物、地理、水土、日常数学、测量、交通和生活工具。避免天气天文扎堆、历史人文、节日和心理建议。一个知识点只保留最常问的一题。
美国 6～9 岁儿童口语英文，优先 2～8 词，问题最多 11 词，回答最多 14 词。说明一个具体原因、功能或观察结果。不要把现象重复一遍当解释，避免不准确的绝对断言和危险实验。使用权威公开说明核实事实，按题号给出可访问链接及支撑要点，允许多题共用同一可靠页面，不抄原文。不能验证的放待审。自查与旧题相似度和可互换答案。
交 H/export/input.csv，UTF-8，八列 id,question,answer,intent,domain,scene,root,keyword，S0930001 起，domain 填简单科普，intent 为具体知识点，root 为常用英文根词，keyword 在题中出现。另交 sources.csv、coverage.csv、rejected.csv 和近邻差异表。不运行共享模型合表。
