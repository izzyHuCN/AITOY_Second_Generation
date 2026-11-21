# EN-CLASSICS-COMPLETION-003：全61篇正文复核＋78首文件缺口

二代任务，由Codex审核。用户已明确要求处理完整现有清单，并允许Harness多agent。只在原来执行029、intake和EN-MEDIA-DISCOVERY-002的既有Second_Generation对话执行；核对身份及无在途任务，不新建／重置对话，不重跑已封存批次。

根 `C:\AITOY_NEW\Second_Generation`。先读本单、同目录`COMPLETION_QUEUE.json`、`ALL61_SOURCE_PLAN.json`、`COMPLETION_INPUT_FREEZE.json`，核对全部冻结输入。所有输入只读。

## 目标与进度口径

清单仍是61故事／81音乐，两个节日共享普通资源。故事存文本、板端实时TTS，不制作整篇故事录音。原文整本已有，Codex已写61份章节候选，但候选边界尚未逐项批准；不能把它们照抄就称61篇已全部可播。

音乐当前实际在盘3份：M055、M056、M006；后者为历史录音试听候选，M055有已知粗口。剩余78首尚无本地完整文件。79首已定位198候选不等于已下载，不再用一轮重复“找视频链接”当作下载交付。

**先完成61篇可独立审阅正文，音乐同时按已有候选处理真实文件取得。** 不以商业权利pending阻止可正常取得文件的内部技术处理；商业分发和儿童适龄仍另记。不得将本任务改成未经下载许可的商业录音抓流／第三方视频转音频批量复制，不绕付费、DRM或访问控制；正常下载／许可允许的视频及用户提供文件可以处理。无购买、登录、接受账号条款、联系第三方或上传授权。

## 并行归属与唯一写入范围

唯一输出根 `C:\AITOY_NEW\Second_Generation\harness\en-classics-completion-003`，执行前必须不存在。已有任何输出则停报，不覆盖。

最多4 worker：text1处理S001—S031；text2处理S032—S061；music1／music2各按队列分配39个ID。分别只写workers/text1、workers/text2、workers/music1、workers/music2（含缓存／脚本／日志／输出）。lead在它们停写后才合并根级结果。禁止并发写共享清单、源文件、english/、默认卡、模型、构建目录；不打开GUI、声卡、麦克风或串口，不烧录、不训练、不运行演示。

## 文本两组：每篇都交正文或具体失败

1. 对照原始整本来源和Codex候选，核实正文起止，不能包含目录、另一故事、网站页眉、PG许可尾文或广告。原始字节保留；正文单独UTF-8输出story_text/Sxxx.txt，不润色、删情节、补写或擅换译本。换行／印刷空白规范化另存可选副本，逐项记处理。
2. 多章作品必须完整：S003圣诞颂歌不能只有第一stave，S012白雪皇后不能只有第一小故事，S053辛巴达不能只有第一航海；不能把嵌套小节当作全篇终点。候选由启发式产生，必须实际读边界与下一标题确认，不能冒称自动规则保证正确。
3. 使用冻结别名和来源修复：Real Princess、Travelling Musicians、Ashputtel、Little Red-Cap、Little Tiny or Thumbelina等按实际版本保留。S051／S052使用已捕获PG13015／37679候选本；旧来源缺篇不伪造为已找到，译本与请求不一致明记待Codex取舍。来源未指明译者时留unknown，不猜名。
4. 登记原始来源路径／SHA、实际原文题名、请求题名、作者／可确认译者、正文起止行／首尾锚点、字符／词数、输出SHA、篇章完整性与疑问。危险情节／古语／疑似译名只标观察，不自行宣布适龄通过。
5. 若正文范围仍无法确定，保留候选与确切阻塞，不写空文件或伪造成功；同一本相同全文可以复用读取，不能把整本多篇合集逐ID复制当独立正文。

文本组输出RESULTS.json，各分配ID恰一行；`body_status`为verified_extraction_candidate／boundary_unresolved／source_missing，`editorial_approved=false`、`native_preflight=not_run`、`child_accepted=false`。每篇有真实正文文件、独立篇目边界证据后才计正文提取。

## 音乐两组：从现有198候选推进实际文件

1. 使用队列已有具体链接和旧结果；只为当前文件缺口补充正常下载／作者开放资源／具体数字购买页。普通网页、流媒体页、MV、搜索摘要、商店首页均不能冒充音频文件或已确认购买入口。不要重做401查询来充进度。
2. 有正常可取得的完整录音才下载，文件放audio/Mxxx，保留原字节和来源／取得依据。具体版本不明时最多给两个明确备选，留Codex决定，不换曲／改艺人／用伴奏／翻唱／AI修复冒认。M006已有不重复下载，M055／M056不重下。
3. 每个实际文件做大小／SHA-256、ffmpeg完整静音解码、实际时长／编码／采样率／声道，完整性对照源资料；不能把试听或转码后的高码率说成完整／无损。单文件上限500MB，不安装第三方下载器、不执行下载程序；不保存歌词全文或账号凭据。
4. 仅在线播放则标streaming_only；确认正常购买页则purchase_required并附具体录音页及实际可见价格／地区（不可见留null）；尚不能确认取得依据则acquisition_basis_unresolved。无下载文件须留具体原因，不能说作品不存在或已完成下载。下载不成功不影响继续后续条目。

音乐组RESULTS.json各39行，包含id、requested_title、artist、prior_candidate_urls、download_status、具体entry、实际文件字段、完整性／版本缺口和可继续动作。三项商业权利及儿童听审始终独立pending，不能将样品技术处理写成商用放行。

## lead汇总与停止

- `STORY_RESULTS_061.json`与`MUSIC_GAPS_078.json`：ID不漏不重、逐文件SHA独核。
- `全量内容进度.md`：正文提取、边界待核、原生可播、音乐实文件、仅在线、需购买分别统计。列所有失败与具体下一步；音乐3份已有＋本批新增和78缺口必须可核算，不能把共用资源算两套数量。
- `DONE.json`：任务ID、四组状态、冻结输入前后差异、实际文本文件数／音乐文件数和字节、首失败。机械完整可记mechanical_complete_pending_codex_review，但`all61_stories_runtime_ready=false`除非另有Codex已核真实nano结果；`all81_music_files_obtained`只有81首均有匹配完整本地文件才可true。
- `output-manifest.json`枚举除自身外所有输出路径／大小／SHA；脚本和日志也不得漏。

不改内容签字、源码、期望或卡包，不接数据库，不删除移动旧源，不开始下一批。完成后停止等待Codex独立审核。阻塞如实留存，不能靠换曲、猜文件名或虚构下载数消除缺口。
