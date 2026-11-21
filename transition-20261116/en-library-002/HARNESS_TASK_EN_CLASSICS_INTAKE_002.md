# EN-CLASSICS-INTAKE-002（用户代转，002新批次）

先读PRODUCT_DIRECTION.json、第二批扩充清单.md、INPUT_FREEZE.json及所列新增/修复CSV。**最新比例为最终全库节日大约10%，本批不强凑任何比例**。001输入/输出不改、不重跑，004回归不重跑。

唯一允许写入：C:\AITOY_NEW\Second_Generation\harness\en-classics-intake-002。
输入目录：C:\AITOY_NEW\Second_Generation\transition-20261116\en-library-002，只读。
另允许只读SOURCE_PLAN中明确列出的001源文和research/classics-expansion-20261116源文，用冻结SHA核对后复制；其他旧目录不动。

不改english/现役TF/源码/根状态/旧冻结/旧Harness，不删除/移动、不装环境、不开GUI/麦克风/声卡/串口、不烧录、不联系他人、不购买或接受账号/模型条款。

## A 固定来源和标题提示

工作目录必须C:\AITOY_NEW\Second_Generation：

```powershell
& 'C:\AITOY_NEW\Second_Generation\english\.venv\Scripts\python.exe' -B -X utf8 'C:\AITOY_NEW\Second_Generation\transition-20261116\en-library-002\collect_expansion.py' collect --out 'C:\AITOY_NEW\Second_Generation\harness\en-classics-intake-002'
```

输出已有则停止。脚本核输入，13源计划尽量复用10个已校验本地源，只新取3个固定URL。来源失败逐项记录后继续（明确允许），不换源/改正文。31新增故事和旧S007/S011提供字面/冻结别名出现提示，不提取改写/猜章界、不自动认定同篇或译本适龄。

中国8篇已有1921/1908英文源线索，记录原题、作者/编者/译者和翻译链，不把现代中文名当已经对定，不把古译孙悟空片段说成完整西游记，也不把The Two Mountains直接标愚公移山。古译有偏见/恐惧/暴力/宗教处只标待审，不自行删改或签字。

## B 48条音乐元数据（44新增＋4旧版本补核）

只填输出MUSIC_METADATA.csv。保持id/artist/title原样；canonical_title和canonical_artist_credit单独记录官网实际拼写/合作credit。崔健冻结请求为用户确认的《快让我在雪地上撒点野》；官方多“这”或“儿”等异名只列canonical/证据，不覆盖请求。

中森明菜曲目拟对应OH NO, OH YES!，竹内まりや原请求プラスティック・ラヴ，西原健一郎需核Tamala合作版。aesthetics跨名下1/4为数字曲目，凭官方Bandcamp确定版本，不编造歌名；Cuba Percussion先按合作团体正式credit核准，不能只凭第三方简介定身份。

Hannes Wader要本人演唱Die Internationale；Do You Hear the People Sing?未指定阵容/master，找作品来源后仍留版本未选，不默认2012电影或某卡司。其他新艺人/曲目见冻结CSV，不可擅自替换。M002/M005/M013/M014为首批补核，不改首批原文件。

每条至多一个艺人/唱片公司/出版方/作者机构的HTTPS来源，写专辑/年份/明确版本及证据。不可访问、仅快照、版本不明必须如实记unavailable/ambiguous，不冒充正文直读；找不到记not_found。三项权利始终pending，元数据命中不等具体master或玩偶随卡分发许可。

**不下载音乐、歌词、曲谱、封面、视频；不从流媒体/YouTube提取，不购买/登录/绕过限制，不联系权利方。** 不按政治题材、语种或名气自动批准/否决；歌词/主题/clean与年龄审核留给Codex。

## C 回执

```powershell
& 'C:\AITOY_NEW\Second_Generation\english\.venv\Scripts\python.exe' -B -X utf8 'C:\AITOY_NEW\Second_Generation\transition-20261116\en-library-002\collect_expansion.py' finalize --out 'C:\AITOY_NEW\Second_Generation\harness\en-classics-intake-002'
```

脚本错误保留首失败停止，不改输入/期望。汇报源复用/新取/失败、31新故事与2补源提示、48曲元数据定位/歧义、输入前后SHA、DONE/输出清单SHA。不得以任务完成宣称内容/授权/TTS/听审/S3通过。完成停止等待Codex审核。
