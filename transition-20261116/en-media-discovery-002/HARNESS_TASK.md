# EN-MEDIA-DISCOVERY-002：四组并行搜集与可取得文件下载

归属 Second_Generation，Codex 审核。用户明确允许 Harness 多 agent 协作；转给原执行 029 和 intake/acquire 的既有对话，不新建、重置或改名对话。先检查无在途任务，再执行本批一次。旧批次不覆盖、不重跑。

工作根：`C:\AITOY_NEW\Second_Generation`。

先读本文件、`CODEX_REVIEW_PREVIOUS_001.json`、`QUEUE_AND_ASSIGNMENTS.json`、`SOURCE_SEEDS.json`、`INPUT_FREEZE.json`，核对所有冻结输入。输入路径均相对工作根。

## 本轮修正

001 的文件哈希通过，但音频目标失败（0 文件）。它只做了有限官网探测；17 项把同页锚点重复算网页；商店主页、未访问购买链接不能证明指定录音一定可购买。不要继承其50/4/7/18分类为已经查明的事实。本轮用真实网络检索扩展渠道，不能换个脚本再照抄旧分类。

样品研发不等待商用部门全部签署。商业三权继续独立 pending；仅因商业分发 pending，不阻止本轮检索或对正常取得文件的工程验证。

## 分工与唯一写入范围

唯一输出根：`C:\AITOY_NEW\Second_Generation\harness\en-media-discovery-002`。执行前必须不存在；已有任何输出即停止报告，不覆盖。

lead 验输入后按 `assignments` 启动最多4个 worker；同一艺人全归一组、歌曲ID互不重叠。各组只写 `workers\g1`、`workers\g2`、`workers\g3`、`workers\g4` 中自己的目录（含脚本、日志、缓存、音频）。lead 只写根级汇总、清单、回执；等全部 worker 停止写入后才合并。禁止并发写共享JSON/CSV/缓存，不占用声卡、麦克风、构建目录、串口；不运行当前演示或训练。

## 每首工作

1. 按队列指定艺人和曲名搜集。官网、官方视频频道（YouTube/Bilibili）、音乐平台具体单曲页（Apple Music、QQ音乐、网易云等）、厂牌、Bandcamp、正常数字购买平台均可作为检索渠道。非官方索引可作定位线索，不能自动认作权利人或 master 证明。不要因初始官网403、JS壳、页面没有下载按钮就放弃所有渠道。
2. 每首至少执行两种检索路径：艺人/曲名的广泛检索；视频或音乐平台的指定曲目检索。任务内有查询模板，允许语言/正式异名优化。每艺人的官方账号可复用证据减少重复，但每首曲目必须有自己的结果。保存实际查询、时间、搜索服务/页面、简短证据与打开的目标页；没有搜索能力必须如实报告 `search_not_executed`，不能拿猜测URL、同页锚点或访问官网替代搜索。
3. 每首最多保留3个有价值候选；优先官方完整音频，其次官方MV，再列其他录音版本备选。必须保存具体视频/歌曲链接、标题、艺人/上传者、官方身份依据、时长（如可核）、版本（录音室/现场/MV/重录/不明）、访问结果、取得方式。不要只给平台首页、商店主页或搜索结果页。仅搜索摘要确认时标 `search_index_only`，正文打不开不得冒充正文核验。
4. 同页面去片段#与追踪参数后去重；YouTube按video_id、Bilibili按BV号/分P去重，不把播放列表参数或t时间戳当另一来源。每个候选先确认与该曲对应；同专辑其他MP3、同名异曲、伴奏/翻唱/AI修复不能冒充用户请求录音。
5. 正常提供下载的文件、有明确再利用许可的资源、或用户明确提供的本地文件可以取得并工程验证；视频源有相应下载/再利用许可时，可用现有ffmpeg本地提取音轨。未经许可的商业录音不通过第三方视频转音频网站或流媒体抓取工具批量复制。仅可在线播放的官方视频/音乐仍保留为已定位资源，不要写成不存在或已下载。没有购买/付款、登录/接受条款、联系他人或绕过访问限制的任务授权。
6. **先核版本、再按实际来源取得。** 不能因具体master尚不确定而完全停止搜集：提交至多两个具体版本备选，由Codex取舍；不要自动替换。Hannes Wader必须本人；LesMis尚未指定阵容。原请求曲目保留，正式异名另列。商业pending继续单列，不阻止有明确正常取得依据的文件。
7. 对真正取得的文件保留原字节、来源、取得依据、大小、SHA-256，完整静音解码并记录实际时长/采样率/声道/编码及码率（可变码率如实记）；完整性另对官方参考时长/版本。不可把预览当全曲；无独立参考时标 `unverified`。网页写4K/HD/无损不算音频实测，转成320kbps/FLAC也不等于原始无损。不自行降噪、混音、移除人声或调整响度，源文件与衍生文件分开保留。每文件上限500MB，拒收超限，禁止部分下载冒充完整。
8. 单曲最多6个去重目标页面、两次失败重试；结果不足就如实留缺口，避免无限搜集。不承诺79首一定全取得。不要保存歌词全文/视频字幕/账号凭据；可保留曲目信息和短证据。禁止安装未知下载器、从第三方站运行脚本或执行下载的程序。

## 交付与验收

各worker交付 `RESULTS.json`、`DONE.json`、自身证据/实际音频与日志，后停止；RESULTS为其分配ID每首一行，至少包含：

- `id`, `artist`, `requested_title`, `searches`（每次query、service、time、实际返回简述/证据路径）；
- `candidates`（url、规范化去重key、title、uploader、official_identity_evidence、verification_level、version、source_duration_s、取得方式与是否允许下载）；
- `files`（真正取得才填写相对路径、字节数、SHA、取得依据、静音解码证据/实际时长/采样率/声道/编码/完整性）；
- `discovery_status`: `candidate_located` / `not_located_after_search` / `search_not_executed` / `access_failed`；
- `file_status`: `downloaded_complete` / `downloaded_completeness_unverified` / `streaming_only` / `purchase_entry_located` / `acquisition_basis_pending` / `not_obtained`；
- 三项商业权利均pending、听审/适龄pending、Codex版本取舍pending；具体失败原因与下一步。

lead核对79 ID无重漏、每首检索证据、URL去重、实际文件SHA及解码；不能把只有商店首页算具体购买页。合并 `RESULTS.json` 和 `曲目来源与文件状态.md`（全部链接、已定位数、取得文件数分别统计）；分列搜索未执行/资源定位/版本待选/实际完整录音/试听文件/需正常购买/访问问题。

生成 `DONE.json`：`mechanical_complete_pending_codex_review` 或 `incomplete` / `failed`，包含四组状态、实际完成搜索ID数、定位曲目数、实下载数/字节、冻结输入前后差异、首失败；`download_goal_achieved` 只按79首均有确认完整的指定录音判定，0文件不得写成目标已完成。`product_accepted=false`、`rights_accepted=false`、GUI/声卡/麦克风/串口/烧录false。

最后写 `output-manifest.json`，枚举除清单自身外全部输出文件的路径、大小、SHA-256。不改english/、生产库、模型DLL、旧输入/期望/旧回执或根状态；不删除移动旧资料、不自动入卡/上传，完成后停止。**来源搜集成功与下载成功、机械执行与目标达成分别报告。**
