# EN-OFFICIAL-MEDIA-ACQUIRE-001

归属二代，由 Codex 审核。转给原来执行 029 系列和本轮 intake 的既有 Second_Generation Harness 对话；不要新开对话，不重跑旧批次。先确认该对话没有在途任务，再执行一次。本任务不包含现场播放或硬件工作。

## 目标和输入

用户已授权内部研发样品的文件搜集。商业部门最终签署不是本批下载、解码、排队的全局前置条件。三项商业分发权状态仍如实单列 pending，不能拿它阻止其他正常可取得文件的处理，也不能将其自动改成 passed。

根目录 `C:\AITOY_NEW\Second_Generation`。

- 先读本文件、同目录 `MEDIA_ACQUISITION_QUEUE_079.json`、`MEDIA_TASK_FREEZE.json`；验证冻结全部输入 SHA-256。
- 依据 `production_library\review-20261116-002\BGM_CANDIDATES_081.csv` 的指定艺人/请求曲名/既有官方来源执行，不能自换曲、改用户题名或冒认具体 master。
- M055/M056 两首已实际取得，不重复下载，不挪动它们；原始证据见同目录 `ACTUAL_AUDIO_ACQUISITION.json`。本批其余 79 首逐项给真实结果。

## 唯一可写范围

`C:\AITOY_NEW\Second_Generation\harness\en-official-media-acquire-001`

执行前目录必须不存在；若已有 DONE 或任何输出，停止并报告，不覆盖、不重跑。本批脚本、缓存、临时文件、下载文件全部在此输出目录内；设置脚本/依赖禁止写 pycache。不安装新依赖、不改变应用账户/配置，不读取凭据或用户其他私有目录。

## 每首执行步骤（顺序处理）

1. 从队列既有官方链接开始，读取普通公开页面。缺页时可查指定艺人/唱片公司官方站或艺人官方 Bandcamp；记录实际访问页面、访问时间、HTTP 状态以及证据。每首最多检查 4 个候选官方页面，不为凑成功数反复重试；403/429 不绕过，记录并处理下一首。允许保存公开 HTML/JSON 元数据，禁止保存账号/支付/会话凭据。
2. 有明确普通公开完整文件下载入口（作者直接提供、官方开放下载、明确公共复用许可）即可正常下载并保留原字节；不要求商业部门本轮签字。若有登录、付款或单独取得本地文件的要求，记录正常购买/取得页面，状态 `purchase_or_user_file_needed`，继续其他条目。本任务没有购买、付款、登录或接受账户条款授权。
3. 不访问盗版源，不绕过 DRM、付费墙或访问控制，不从仅供在线播放的商业流抽取录音，不用第三方视频/流媒体下载站。不下载歌词全文、MV、视频。下载许可证允许的录音时保留来源、许可和署名；不得把官网提供试听误报为完整文件。
4. 录音版本不明，标 `master_ambiguous`，不擅选现场/翻唱/重录/电影/卡拉 OK 替代。已有指定本人 Hannes Wader 的 Die Internationale 不能换成其他演唱者；Do You Hear The People Sing? 尚未指定阵容，先列正常版本入口、待 Codex 取舍。
5. 实际文件放 `audio\<ID>\`；保留原格式，每文件上限 500MB，先检查响应 MIME/大小，超限不作部分成功。对实际下载文件计算大小、SHA-256；使用现有 `english\tools\audio\ffmpeg.exe` 完整静音解码到 pipe/nul，记录退出码、实际时长、采样率/声道，不打开声卡，不保存整段解码 PCM。以官方完整时长/曲目信息核完整性；无法确认时标 `completeness_unverified`，不能靠成功解码冒称完整 master。
6. `source_status`、`download_status`、`completeness_status`、`commercial_rights_status`、`child_listening_status` 分开记。来源存在、文件已得、技术可读、适龄、商业分发是不同结果；不要将“找到链接”写成音频已入卡。已知歌词风险可记事实提示，不自行删除曲目或做最终适龄决策。

## 输出

- `ACQUISITION_RESULTS.json`：准确 79 行，ID 不重不漏；每行含请求艺人/曲名、访问页面、录音版本、下载/购买/用户文件入口、实际结果/原因、文件路径/大小/SHA/解码/完整性证据、三项商业权利 pending、听审 pending。空结果也必须给具体原因，`not_found` 仅指本批未找到所需入口，不能断言作品不存在。
- `READABLE_SUMMARY.md`：实际完整/完整性未确认/需购买或用户文件/版本待定/访问失败分别统计，列待 Codex 判断项和全部可用链接。
- `evidence\`、`audio\`、本批 stdout/stderr 与机械脚本（如使用）。
- `DONE.json`：任务ID、状态 `mechanical_complete_pending_codex_review` 或 `failed`、冻结输入前后哈希差异、逐状态统计、实下载数/总字节、GUI/声卡/麦克风/烧录均 false、`product_accepted=false`、`rights_accepted=false`、完整执行/部分执行/首失败如实标记。
- `output-manifest.json`：枚举所有输出文件的相对路径、大小、SHA-256，清单自身除外；不得漏掉 DONE/日志/音频。

完成即停止，不自动导入生产库、不改默认卡包、不改 english/ 模型源码/原冻结/历史回执，不删除、移动旧文件。不要重跑 001/004/intake，也不要开始其他批次。回执交 Codex 独立核验。
