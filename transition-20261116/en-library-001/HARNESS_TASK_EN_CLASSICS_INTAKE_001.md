# EN-CLASSICS-INTAKE-001（用户代转）

先读本任务与同目录PRODUCT_DIRECTION.json、三份CSV、INPUT_FREEZE.json。只做源文件收集/目录元数据，不决定作品、适龄、授权或替换现役内容。不重跑001/004旧回归。

唯一写目录：C:\AITOY_NEW\Second_Generation\harness\en-classics-intake-001。
输入目录：C:\AITOY_NEW\Second_Generation\transition-20261116\en-library-001，全部只读。不得改english、现役TF、源码、原冻结或根状态；不删除/移动旧文件，不装依赖，不打开GUI/声卡/麦克风、串口或烧录，不发邮件/消息，不联系权利方，不接受账户/模型许可条款。

## 步骤A：14个固定源本

工作目录C:\AITOY_NEW\Second_Generation。只执行：

```powershell
& 'C:\AITOY_NEW\Second_Generation\english\.venv\Scripts\python.exe' -B -X utf8 'C:\AITOY_NEW\Second_Generation\transition-20261116\en-library-001\collect_classics.py' collect --out 'C:\AITOY_NEW\Second_Generation\harness\en-classics-intake-001'
```

输出目录已有则停止，不覆盖。脚本只取14个明确Gutenberg文本URL、留原文/许可、SHA、标题/作者/译者字段及30篇标题出现提示；每源最多2MB。单项网络/标题缺失记录失败后继续其余项，是明确允许的批处理，不自行换URL/版本或改源文。找不到章名仅标待核，不能假提取成功或重写情节。

## 步骤B：30首候选的官方元数据

仅填写新输出MUSIC_METADATA.csv，保持id/artist/title原样。为每首找到至多一个艺人官网/官方唱片公司/出版方/作者机构的页面，记录HTTPS URL、页面主体/专辑/年份/明确的录音版本；找不到写not_found，不可用写unavailable，重名/版本不明写ambiguous。三个权利列必须全部保留pending，不能凭流媒体上架、词曲年代久远或免费试听说可分发。

不下载任何商业歌曲录音、歌词、曲谱、封面/视频，不从YouTube/Spotify/Apple Music提取或录屏转音频，不购买、不登录/绕过访问限制。官方平台页面可作元数据定位，但不等下载/玩偶随卡分发授权。作品原作与具体录音分别待Codex审核。不得另选歌手/曲目补缺，不把成人题材判断成已适龄。

30首中6首节日、24首普通；30篇故事同样6/24，以篇目数各自计算，不按字节或时长凑比例。Danse macabre是作曲名目，演奏者/录音仍未选，不能编造；西原健一郎两条英文曲名及feat版本也必须据官方核实，查不到留空。

## 步骤C：封清单与DONE

```powershell
& 'C:\AITOY_NEW\Second_Generation\english\.venv\Scripts\python.exe' -B -X utf8 'C:\AITOY_NEW\Second_Generation\transition-20261116\en-library-001\collect_classics.py' finalize --out 'C:\AITOY_NEW\Second_Generation\harness\en-classics-intake-001'
```

任何脚本错误保留首失败并停止，不修输入/程序。缺失来源/元数据如实汇报，不按完成行数宣称授权、内容、TTS或实板通过。回执包括14源成功/失败数、30曲元数据定位/缺失数、输出清单和DONE SHA、输入前后SHA无变化，完成停止等待Codex判读。
