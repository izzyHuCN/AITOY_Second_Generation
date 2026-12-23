# MiniMax E · DeepSeek V4.1 · 公开真人短句采集与隔离

先读同目录 [共用约定](共用约定.md)，严格执行其中的路径、安全和回执要求。你的唯一可写工作区为 `C:/AITOY_NEW/Second_Generation/transition-20261208/en-asr-target/specialized-asr/core-rebuild/真人定向采集/093/E/`。先确认根目录和 092 基线可访问，再自行创建工作区。交付前把脚本及关键结果放入自己 export、ready 或 merged 子目录之一。只做本单。

只在 E/ 工作。读 092/short/{REPORT.md,verify.py,manifest.csv}、092/word_coverage.csv、092/cloud/target_changes.csv。以聚合词频和错误类型选词，不复制评测句。优先 happy、mad、sad、miss、hungry、not 及否定/改口，并兼顾 game、paper、class、food、toy。不要把单词片段、合成音或从长句中剪下的片段混作完整短句。

先扫本机有明确来源的公开训练集索引和缓存，再查可合法下载、许可明确的公开语料。优先按元数据匹配再取原片，单路限速，不登录、不绕限制、不下载无关大包。新增网络数据按本轮工作预算先控制在 6 GiB 内，保留来源 URL、版本、分片、许可及字节账。优先取得不同新说话人，争取 1000 条和 100 个编号，不够如实报缺，不降低要求。
仅取 2～5 个英文词的独立完整原句，保留原片来源和转写，核验时长、首尾、噪声、削波、读音可疑、词表、文本和 PCM 去重。核对 091、092 与历史留出音频、规范文本及说话人隔离，确认与 7000 题的交叉情况，候选分训练/新盲留/隔离，分组按说话人先切，同一人不跨组。排除不清楚授权和身份冲突的项目。不得自称逐条听审。
交 E/export/manifest.csv 和 short.pcm，字段与字节布局参照 092/short，role 明确，盲留另存本机不入 export。另交 word_gap.csv、sources.csv、excluded.csv、离线核验脚本与报告。按新增编号、历史复用编号、独立文本、分钟、目标词说话人数分别统计。交 D 前复读全部字节校验。
