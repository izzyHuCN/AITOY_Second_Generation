# EN-WORLD-CLASSICS-EXTRACT-005

请在原有的二代 Harness 会话执行本批。任务是按已定目录取得新增939篇的英文正文并回报。S001–S061为现役版本，仅用于去重。以本批 `catalog-1000-final` 目录为准，旧的 EN-CLASSICS-EXTRACT-004 任务已被替代。

## 开始前

运行以下输入检查，核对无重复在途任务。本批唯一输出目录是 `C:\AITOY_NEW\Second_Generation\harness\en-world-classics-extract-005`。按 `SOURCE_BATCHES.json` 的六组实施，每组只写自己的 `group-1` 至 `group-6` 子目录。结果由 Lead 合并。正文锁定到 `DOWNLOAD_939.json` 的编号，来源和篇名。

```powershell
C:\AITOY_NEW\Second_Generation\english\.venv\Scripts\python.exe -B C:\AITOY_NEW\Second_Generation\transition-20261118\en-world-classics-1000\verify_task.py
```

## 取得正文

1. 如有 `existing_cached_source_path`，先按冻结清单校验并复用原典。否则优先取 `text_url` 的具名作品或 `edition_url` 的实际版本。多个条目共用一部选集时，以可独立取全的版本复用一次下载。若对应网站返回404、503或妨碍正文定位，记录访问结果。只可用同一英文版本的正常公开镜像，并记录真实来源和版本依据。`named_evidence` 指向选编证据，和下载地址分别记录。
2. 提取完整英文故事为 UTF-8 文本。每篇保留原题、作者或口传传统、编者和译者（未知字段标未知）、来源网址、源文件SHA-256、正文边界、正文SHA-256、字节数和实测词数。保留必要段落和分章，完整长篇算一个作品。若正文含介绍文字、脚注、图说或授权声明，记录各类内容从何处去除。正文内容保持所选版本原样，由负责会话另审适龄性与采用版本。
3. 对939篇相互和现役61篇跑正文哈希及规整后指纹。按 `DEDUPE_REVIEW.json` 的近似标题、有同名版本的条目，以及正文相似线索复看人物、主要事件和结局。同一故事的异名、异译和重讲列为疑似重复，并指出对应编号。情节或母题稍相似但各有独立故事的条目保留。标题相似分数不能代替判定。候补表只供 Codex 决策。
4. 全部939个编号逐条写到顶层 `RESULTS.json` 的 `entries` 数组，一编号一条，字段至少含 `id`、`status`。状态使用 `extracted_pending_editorial_review`、`source_unavailable`、`boundary_unresolved` 或 `possible_duplicate_pending_review`。已提取记录须有 `body_path`（相对本批根目录）、`body_sha256`、`source_url`、`source_sha256`、`edition`、`boundary`、`words`。疑似重复记录对应编号、情节对照和判断证据。其余失败记录原网址和实际失败原因。为每个问题保留回执，缺项无须以同类故事代替。

## 汇总验收

写 `output-manifest.json`，以 `files` 数组列出普通输出文件的 `path`、`bytes` 和 `sha256`，清单不列清单自身和 DONE。保留全部原典和过程报告。写 `DONE.json`，含 `task_id`、`status`、`counts`、源和正文问题、首个失败、本次真实输入冻结核验与下载量。无失败使用 `mechanical_complete_pending_codex_review`，有取材问题用 `partial_pending_codex_review`。

```powershell
C:\AITOY_NEW\Second_Generation\english\.venv\Scripts\python.exe -B C:\AITOY_NEW\Second_Generation\transition-20261118\en-world-classics-1000\verify_task.py --results
```

输入及现有原典、卡包、源码、数据库、音频和旧回执保持原样。任务范围是文本取得和机械核对。版本、儿童适龄、权益和最终入库由 Codex 审核。交回执后结束。
