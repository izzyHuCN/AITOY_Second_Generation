# 清理前盘点 INVENTORY（cleanup-001）

- 执行时间：2026-11-20 17:00 起（Asia/Shanghai）
- 执行者：disk-cleanup 子代理（root: lead）
- 工作目录：C:\AITOY_NEW\Second_Generation
- 授权：用户已授权清理 C:\AITOY、C:\AITOY_BACKUPS、C:\Android、C:\flutter 及 C:\AITOY_NEW 内确定可再生成文件
- 约束：只做清理与只读核验；不改代码、不构建、不开麦克风/声卡/串口/烧录；只用 Remove-Item -LiteralPath，禁止通配符删除

## A. 初始基线

| 项 | 值 |
|---|---|
| C: 可用空间（删除前） | 97.206 GB |
| C: 已用空间（删除前） | 336.257 GB |
| 采集命令 | Get-PSDrive C（17:00 左右） |

## B. 目标体积盘点（删除前实测）

| 目标 | 文件数 | 大小 |
|---|---|---|
| C:\AITOY | 313 | 294.66 MB (0.288 GB) |
| C:\AITOY_BACKUPS | 30,739 | 22,812.16 MB (22.277 GB) |
| ├ C:\AITOY_BACKUPS\SG_20261120_021 | 25,449 | 21,674.27 MB (21.674 GB) |
| └ C:\AITOY_BACKUPS\aitoy-archive-work | 5,289 | 617.89 MB (0.603 GB) |
| C:\Android | 44,636 | 2,967.65 MB (2.898 GB) |
| C:\flutter | 18,872 | 3,125.28 MB (3.052 GB) |
| 合计（计划删除） | 79,560 | 29,199.75 MB ≈ 28.52 GB |

## C. C:\AITOY 只读核验

顶层只有 xiaozhi-server：data / models / mysql / redis / patches / uploadfile，根目录 0 个散文件。
无源码树（无 main.py / core / config.yaml）、无 .git、无 docker-compose、无项目 README（唯一 README 是 vosk 模型自带说明）。

| 子目录 | 文件数 | 大小 |
|---|---|---|
| data | 16 | 3.11 MB |
| models | 14 | 57.49 MB |
| mysql | 214 | 230.65 MB |
| patches | 68 | 3.39 MB |
| redis | 1 | ~0 MB |
| uploadfile | 0 | 0 MB |

patches 内容为旧小智云端路线运行时补丁：aitoy_music_route.py、qwen3_asr_flash_guarded.py、doubao_stream_apikey.py、sitecustomize.py、connection.py、edge_tts_postprocess.py 及大量 .bak-20261019/1020/1021 备份；含 SHA256SUMS.txt。判定：旧路线运行时数据，无新项目迹象 → 可整目录删除。

## D. C:\AITOY_BACKUPS 备份核验（删除前置条件）

### D1. GitHub release
- 仓库：izzyHuCN/aitoy-archive（gh 已登录 izzyHuCN）
- release：second-generation-20261120-v1（Latest，未草稿、未预发布，tagName 一致）
- 资产数：9 个（package.json + part001..part008），state 全为 uploaded
- 远端大小与本地逐项一致：part001..007 = 536,870,912 B；part008 = 366,970,880 B；package.json = 2,444 B

### D2. 本地 SHA256 逐项核验（对照 release/package.json）
全部 8 个 part：size OK + hash OK。

| 资产 | 大小(B) | SHA256 核验 |
|---|---|---|
| part001 | 536,870,912 | OK 1f977479f4b30c5bdf9c2894461f790706e92fea99cef43967e76c0481d02dd2 |
| part002 | 536,870,912 | OK 159cc6a169f45da035f53cd488028e09839d9f09f100bb973f0a2763e1c1253c |
| part003 | 536,870,912 | OK 43f53e35af3e75f9dd09cf6dd37439d07347556f0a063d99284d36fd5dd929f3 |
| part004 | 536,870,912 | OK 9473b1a56d71b55fd67b8047c2f0e90354115ae1572279ed0909d5ee1ded1e8f |
| part005 | 536,870,912 | OK 15bbc1ecd3d23391d5b25262691ee77c7876b7a45ae96813d22116b2ec74b0bc |
| part006 | 536,870,912 | OK 4cbe896970e67267285712b83b9a448bec871a4b4ff510a70a09bfdff165e7f8 |
| part007 | 536,870,912 | OK bfee611656831f303f57528dd9191aac64966c3d44c68b3ed900bbc32f2cd8ab |
| part008 | 366,970,880 | OK e3d65cca413ba6093cf73224de99fb6adf665925ad64ffa92a6dabd76a7f1431 |
| package.json | 2,444 | OK ca3cd4ae2b9c09ca2da6d6752a6a922b7fa3c1fc6bf9757609ce9c1058980d37（与 release asset digest 一致） |

### D3. 本地整 tar 核验
- second-generation-20261120.tar：4,125,067,264 B，SHA256 = f4993373aa08f948a3ef37a06e727d61272ca5a1a39ab26a0272216349158283 → 与授权值/package.json 完全一致（tar 与 parts 均已核验，不是二选一）
- parts 合计 = 536,870,912 × 7 + 366,970,880 = 4,125,067,264 B，与 tar 大小自洽。

### D4. aitoy-archive-work git 状态
| 项 | 结果 |
|---|---|
| remote origin | https://github.com/izzyHuCN/aitoy-archive.git |
| status -sb | ## main...origin/main（干净，无改动） |
| HEAD | dac6cc59c1a4f201f3f22f5a3cc641777303584f |
| origin/main | dac6cc59c1a4f201f3f22f5a3cc641777303584f（一致） |
| ahead/behind | 0 / 0 |
| 未推送提交 | 无 |
| stash | 无 |
| fetch | 成功，新增 tag second-generation-20261120-v1 |

### D5. 排除项不会因删本地而丢失
tar 明确排除 english/output/asr-captures（原始儿童/家庭录音）与 3 个 secret 文件；已核验这些路径仍完整存在于现役工作区 C:\AITOY_NEW\Second_Generation（asr-captures 280 文件 11.7 MB；3 个 secret 文件均在）。stage\TREE 为现役工作区副本（硬链接去重），不含独有数据。

结论：release + tag + 已推送归档仓库三者在远端完整，本地快照可删。回退方式见 CLEANUP_REPORT.md。

## E. C:\Android 只读核验

顶层仅有 Sdk（无本地 app 工程、无 keystore）。
- 组件：platforms android-34/35/36；build-tools 36.0.0/37.0.0；ndk 28.2.13676358；cmake 3.22.1；cmdline-tools latest；platform-tools
- 全盘仅 1 个 .pfx：cmake 模板自带的 Windows_TemporaryKey.pfx（非项目签名）
- 无 pubspec.yaml / settings.gradle 工程文件
- 结论：可重装工具链 → 可删

## F. C:\flutter 只读核验

| 项 | 结果 |
|---|---|
| remote origin | https://ghfast.top/https://github.com/flutter/flutter.git（镜像，允许） |
| 分支/HEAD | stable / 6a19cca56475dbfba1478ee68d7bd0c2ef891da1（Update changelog for 3.47.5） |
| git status --porcelain | 0 行（干净，无未提交改动） |
| 版本 | 3.47.5（describe --tags = 3.47.5） |
| 跟踪 | stable 跟踪 origin/stable，behind 13（无本地领先提交） |
- 结论：flutter/flutter 标准 clone，无本地改动 → 可删，可重克隆

## G. 星优 app 源工程（GitHub 复原依据）

- 仓库：izzyHuCN/xingyou_app（private，master，size 2762 KB）
- 根目录含：pubspec.yaml、pubspec.lock、lib/、android/、ios/、assets/、data/、test/、tool/、l10n.yaml
- 最近提交：2026-10-24T06:43:45Z 488c55f1 "archive: preserve non-credential Wi-Fi error-message fixture"；前一条 d1f7a7c8 2026-10-24T05:51:02Z "archive: preserve final project sources and independent restart documentation"
- 工程要求：Dart >=3.0.0 <4.0.0，Flutter >=3.10.0（当前 3.47.5 满足）
- 结论：源工程在 GitHub 完整；SDK/Flutter 可重装复现

## H. C:\AITOY_NEW\Second_Generation 体积分布（清理前）

| 目录 | 文件数 | 大小 |
|---|---|---|
| english | 15,535 | 1.877 GB |
| production_library | 1,523 | 3.325 GB |
| harness | 3,892 | 1.313 GB |
| transition-20261117 | 4,420 | 6.464 GB |
| transition-20261115 | 939 | 0.504 GB |
| transition-20261116 | 9,295 | 0.350 GB |
| tools | 101 | 0.377 GB |
| hardware-review | 73 | 0.044 GB |
| research | 81 | 0.022 GB |
| transition-20261118/19/20 | 82/97/124 | 0.023/0.017/0.006 GB |
| .dsh-vision-router | 5 | 0.001 GB |
| 合计（含根文件） | 36,176 | 14.325 GB |

english 子目录：.venv 66.29 MB、downloads 361.71 MB、tools 819.01 MB、reports 345.03 MB、vendor 245.86 MB、output 38.48 MB、packages 19.54 MB、build 3.9 MB。
C:\AITOY_NEW 其他：coordination 0.335 GB、First_Generation 1.117 GB。

## I. 本轮 E 项可删缓存（删除前实测）

| 项 | 文件数 | 大小 | 判定 |
|---|---|---|---|
| english\__pycache__ | 17 | 218 KB | 删（字节码缓存） |
| english\.pytest_cache | 不存在 | 0 | 无需处理 |
| 全树 *.pyc（__pycache__ 外） | 0 | 0 | 无需处理 |
| english\downloads\llvm-mingw-20261104-ucrt-x86_64.zip | 1 | 182.19 MB | 删（已解压至 english\tools\llvm-mingw-20261104-ucrt-x86_64，9070 文件 718.23 MB） |
| english\downloads\sanoTTS.zip | 1 | 153.61 MB | 删（已解压至 english\vendor\sanoTTS-18e26b2…，3049 文件 212.72 MB） |
| english\downloads\babytalk.zip | 1 | 25.92 MB | 保留（不在本轮授权清单，列候选；已解压至 english\vendor\babytalk-25c9a7…） |
| english\vendor\sanoTTS…\pypkg\sanotts\__pycache__ | 11 | 220.7 KB | 保留（vendor 保护区，体积可忽略，列候选） |

## J. 删除执行计划（按序）

1. C:\AITOY → 删除（旧云端路线运行时数据）
2. C:\AITOY_BACKUPS → 删除（D 节全部核验通过后）
3. C:\Android、C:\flutter → 删除（E/F 节核验通过后）
4. english\__pycache__、english\downloads 两个 zip → 删除
5. 复测 C: 可用空间，写 CLEANUP_REPORT.md
