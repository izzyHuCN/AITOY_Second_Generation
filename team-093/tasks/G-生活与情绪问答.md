# MiniMax G · DeepSeek V4.1 · 生活与情绪问答

先读同目录 [共用约定](共用约定.md)，严格执行其中的路径、安全和回执要求。你的唯一可写工作区为 `C:/AITOY_NEW/Second_Generation/transition-20261208/en-asr-target/specialized-asr/core-rebuild/真人定向采集/093/G/`。先确认根目录和 092 基线可访问，再自行创建工作区。交付前把脚本及关键结果放入自己 export、ready 或 merged 子目录之一。只做本单。

只在 G/ 工作。先读 092/content/combined.csv、092/word_coverage.csv、092/content/自审.md。按高频根词→场景→实际需求→问题和专属回答扩展。先做词和场景覆盖表，再写问答。目标 650 条高质量候选，按每批 50 条分段保存并去重。覆盖至少 25 个生活场景，优先打招呼、接话、想一起玩、家庭、上学、用餐、出门、邀请与婉拒、分享、冲突修复、孤单、紧张、失望和求助。已有词有新意图可以复用。避开具体科学知识和节日，勿换人名或物品批量套句。
英文面向美国 6～9 岁儿童，问题或自然话轮优先 2～8 词，最多 11 词，回答优先 5～12 词，最多 14 词。简短、温暖、直接针对所说内容。不能承诺设备有联网、看见、定位或记住家庭隐私的能力，不引导孩子保密或依赖玩偶。不要套固定反问，不能用一句万能回答覆盖多个问题。自己做一次与旧库及新增的近义对照，剔除可互换问答。
交 G/export/input.csv，UTF-8，八列顺序 id,question,answer,intent,domain,scene,root,keyword，编号 L0930001 起，domain 填生活与情绪，intent 写清具体需求，root 为英文常用根词，keyword 必须在问题中出现。另交 coverage.csv、rejected.csv 和近邻差异表。不要运行共享模型合表。
