# 093/H 可重跑脚本

本目录是 H 角色（跨领域科普问答）的核心脚本与结果依赖。所有脚本只读写 `093/H/`，092/091 等目录只读。

## 文件

- `validate.py`：校验 600 行草稿或 `export/input.csv`（列、ID 顺序、ASCII、关键词入题、词长上限、词长软目标、重复检测）。
- `near_check.py`：用本地冻结 MiniLM 教师（`D0/052/control/minilm.py`、`D0/090/content/emb.pt`、`D0/092/content/cache.pt`）计算与 `092/content/combined.csv` 的最近邻；需要 torch 环境。
- `mapping.py`：24 个子领域的来源匹配规则与 URL 表（394 键 / 392 唯一 URL）。
- `differences.py`：`max_score >= 0.70` 的 128 条逐条中文差异说明。
- `build_final.py`：从 `H/work/draft_all.json`、`H/work/sim/batch_12.json`、`H/work/sources/*.json` 重新生成 `H/export/` 的 6 个 CSV，并把证据索引写入 `scripts/data/`。
- `data/draft_all.json`：600 行草稿（含 `src`、`support` 字段）副本。
- `data/source_evidence_index.json`：已保存公开检索结果的 URL→标题/摘要索引（缩略）；当 `work/sources/*.json` 不存在时作为构建回退。

## 复跑（PowerShell，从 Second_Generation 根目录）

```powershell
Set-Location 'C:/AITOY_NEW/Second_Generation'
$py = 'C:/AITOY_NEW/Second_Generation/transition-20261116/en-library-005/content-tools-venv/Scripts/python.exe'
$torchPy = 'C:/AITOY_NEW/Second_Generation/transition-20261208/en-asr-target/specialized-asr/handoff/zcode-ctc/.venv/Scripts/python.exe'
$H = 'C:/AITOY_NEW/Second_Generation/transition-20261208/en-asr-target/specialized-asr/core-rebuild/真人定向采集/093/H'

# 1. 校验（默认读 work/drafts/batch_*.json；也可传 export/input.csv）
& $py "$H/export/scripts/validate.py" "$H/export/input.csv"

# 2. 近邻重算（约 1-2 分钟；输入为草稿，输出到 H/work/sim/batch_12.json）
& $torchPy "$H/export/scripts/near_check.py" "$H/export/scripts/data/draft_all.json" "$H/work/sim/batch_12.json"

# 3. 重新生成 export 表
& $py "$H/export/scripts/build_final.py"
```

说明：`near_check.py` 的路径在脚本内自适应（`export/scripts` 下运行时 H 为两级父目录）；`build_final.py` 在无 `work/sources` 时回退读 `scripts/data/source_evidence_index.json`（此时 B 级证据来自缩略索引）；`draft_all.json` 在无 `work/` 时回退读 `scripts/data/draft_all.json`。

## 已知限制

- 来源核验是公开 web 搜索的**标题/摘要级**，不是逐页全文精读；B 级 592 行（371 个唯一 URL），C 级 8 行（6 个唯一 URL，见 `export/pending_review.csv`）。
- 未做儿童听审、TTS/音频、实板或端侧部署验证；未运行共享模型合表。
- `export/pending_review.csv` 另有 1 条题目/答案表述待复核（S0930370）。
