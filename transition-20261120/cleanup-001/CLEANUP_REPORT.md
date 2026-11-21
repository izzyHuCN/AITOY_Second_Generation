# C 盘清理报告（cleanup-001）

- 执行时间：2026-11-20 17:00—17:15（Asia/Shanghai）
- 执行者：disk-cleanup 子代理（root: lead）
- 工作目录：C:\AITOY_NEW\Second_Generation（未改动任何代码/文档内容）
- 授权：用户已授权删除 C:\AITOY、C:\AITOY_BACKUPS、C:\Android、C:\flutter，以及 C:\AITOY_NEW 内确定可再生成文件
- 安全约束执行情况：每次删除前 Resolve-Path 并打印绝对路径、校验不是 C:\ / C:\AITOY_NEW / C:\AITOY_NEW\Second_Generation 根；全部使用 Remove-Item -LiteralPath（无通配符）；先写 INVENTORY.md 证据再删。

## 一、结论摘要

| 指标 | 值 |
|---|---|
| C: 可用空间（清理前 17:00） | 97.206 GB |
| C: 可用空间（清理后 17:13） | 111.757 GB |
| 实测释放 | **+14.551 GB** |
| 删除文件逻辑大小合计 | 28.851 GB（79,560+ 文件） |
| 删除的大目录 | 4 个（C:\AITOY、C:\AITOY_BACKUPS、C:\Android、C:\flutter） |
| 删除的小项 | 3 个（english\__pycache__、downloads 两个源码 zip） |

**为什么逻辑大小 28.85 GB 而实测只释放 14.55 GB**（两项均已实测确认，不是估算）：
1. C: 启用了 NTFS 压缩（文件属性为 Compressed；在 C:\flutter 取样已确认，C:\AITOY_NEW 目录也标记“新文件将压缩”），压缩率约 0.6—0.7。
2. C:\AITOY_BACKUPS 的 stage\TREE 是硬链接去重快照：逻辑 14.33 GB，唯一内容仅 4.10 GB（package.json 记录 hardlinks 7326、copies 18090；RESTORE.md 说明副本用 NTFS 硬链接）。删除时同一份数据只释放一次。
3. 逐项相加与总量相差约 0.07 GB，来自测量时点的并发磁盘活动（同为只读量测，不影响结论）。

## 二、已删除项与证据

### 1) C:\AITOY（旧小智云端路线运行时）
- 路径校验：Resolve-Path = C:\AITOY，通过根目录保护检查
- 删除前：313 文件 / 294.66 MB；仅 xiaozhi-server（data/models/mysql/redis/patches/uploadfile），根目录 0 散文件；无源码树、无 .git、无 README/docker-compose
- patches 为旧云端路线文件：aitoy_music_route.py、qwen3_asr_flash_guarded.py、doubao_stream_apikey.py、sitecustomize.py 等 + 大量 .bak-20261019/1020/1021
- 执行：Remove-Item -LiteralPath C:\AITOY -Recurse -Force；耗时 <1s；事后 Test-Path = False
- 观测释放：97.138 → 97.203 GB（+0.065 GB；该目录几乎全是可高压缩/稀疏的 mysql 与模型数据）

### 2) C:\AITOY_BACKUPS（本地备份快照与归档仓库克隆）
- 路径校验：Resolve-Path = C:\AITOY_BACKUPS，通过
- 删除前：30,739 文件 / 22,277.16 MB（SG_20261120_021 21.674 GB；aitoy-archive-work 0.603 GB；gitconfig-aitoy）
- 前置核验全部通过（见第三节），执行：Remove-Item -LiteralPath C:\AITOY_BACKUPS -Recurse -Force；32.7s；事后 Test-Path = False
- 观测释放：97.202 → 107.445 GB（+10.243 GB）

### 3) C:\Android（Android SDK）
- 路径校验：Resolve-Path = C:\Android，通过
- 删除前：44,636 文件 / 2,967.65 MB；仅 Sdk（无 app 工程、无 keystore；唯一 .pfx 是 cmake 自带模板）
- 组件：platforms 34/35/36、build-tools 36.0.0/37.0.0、ndk 28.2.13676358、cmake 3.22.1、cmdline-tools latest、platform-tools
- 执行：Remove-Item -LiteralPath C:\Android -Recurse -Force；32.2s；事后 Test-Path = False
- 观测释放：107.443 → 109.249 GB（+1.806 GB）

### 4) C:\flutter（flutter/flutter stable clone）
- 路径校验：Resolve-Path = C:\flutter，通过；删除前已确认 git status --porcelain 为空（无未提交改动）
- 删除前：18,872 文件 / 3,125.28 MB；origin = ghfast.top 镜像的 flutter/flutter；stable 6a19cca5（3.47.5），behind 13、无本地领先提交
- 执行：Remove-Item -LiteralPath C:\flutter -Recurse -Force；19s；事后 Test-Path = False；Pub 缓存 C:\Users\26922\AppData\Local\Pub\Cache 完好
- 观测释放：109.248 → 111.430 GB（+2.183 GB）

### 5) C:\AITOY_NEW\Second_Generation 内可再生成项
| 路径 | 删除前 | 结果 |
|---|---|---|
| english\__pycache__ | 17 文件 / 218 KB | 已删 |
| english\downloads\llvm-mingw-20261104-ucrt-x86_64.zip | 182.19 MB | 已删（对应解压目录 english\tools\llvm-mingw-20261104-ucrt-x86_64 保留，9070 文件 718 MB） |
| english\downloads\sanoTTS.zip | 153.61 MB | 已删（对应 english\vendor\sanoTTS-18e26b2… 保留，3049 文件 212.7 MB） |
- 未发现 english\.pytest_cache；__pycache__ 之外的 *.pyc 数量为 0；未触碰 .venv。
- 观测释放：111.430 → 111.757 GB（+0.327 GB）
- 保留：english\downloads\babytalk.zip（25.92 MB，不在授权清单，列候选）、PROVENANCE.json。

## 三、备份核验结果（删除 C:\AITOY_BACKUPS 的依据）

| 核验项 | 结果 |
|---|---|
| GitHub release | izzyHuCN/aitoy-archive release second-generation-20261120-v1 存在（Latest，非草稿/预发布） |
| 资产数量 | 9 个（package.json + part001..008），state 全为 uploaded |
| 远端大小 vs 本地 | 全部一致（part001..007 各 536,870,912 B；part008 366,970,880 B；package.json 2,444 B） |
| 8 个 part 本地 SHA256 | 8/8 与 package.json 记录一致（size+h重 全 OK） |
| package.json | SHA256 ca3cd4ae2b9c09ca2da6d6752a6a922b7fa3c1fc6bf9757609ce9c1058980d37，与 release asset digest 一致 |
| 整 tar | 4,125,067,264 B，SHA256 f4993373aa08f948a3ef37a06e727d61272ca5a1a39ab26a0272216349158283 = 授权值（tar 与 parts 均核验，不是二选一） |
| 归档仓库 git | remote=izzyHuCN/aitoy-archive；status 干净；HEAD=origin/main=dac6cc59c1a4f201f3f22f5a3cc641777303584f；ahead/behind 0/0；无未推送提交、无 stash |
| 下载路径实测 | gh release download 取回 package.json，大小 2,444 B、SHA256 与远端/本地一致（证明按 tag 下载可用） |
| 排除项 | tar 排除的 english/output/asr-captures（280 文件 11.7 MB）与 3 个 secret 文件仍完整保留在现役工作区 |

## 四、回退方法（删除后仍可用 GitHub 复原）

### 4.1 二代工作区快照（C:\AITOY_NEW\Second_Generation 的 EN-MATCH-021 状态）
```powershell
# 1) 下载 8 个 part + package.json 到一个新目录
gh release download second-generation-20261120-v1 --repo izzyHuCN/aitoy-archive --dir D:\restore\SG_20261120_021
# 2) 按 package.json 逐个校验 part 的 size/sha256
# 3) 按名称顺序合并
$out = [IO.File]::Create("second-generation-20261120.tar")
Get-ChildItem second-generation-20261120.tar.part* | Sort-Object Name | ForEach-Object {
  $in=[IO.File]::OpenRead($_.FullName); $in.CopyTo($out); $in.Dispose() }
$out.Dispose()
# 4) 校验整 tar（必须等于 f4993373aa08f948a3ef37a06e727d61272ca5a1a39ab26a0272216349158283）
Get-FileHash second-generation-20261120.tar -Algorithm SHA256
# 5) 解到一个全新空目录，不要覆盖现役工作区
tar -xf second-generation-20261120.tar -C D:\restore\SG_20261120
```
- Linux/macOS：cat second-generation-20261120.tar.part* > second-generation-20261120.tar
- release 页面：https://github.com/izzyHuCN/aitoy-archive/releases/tag/second-generation-20261120-v1
- 快照内容：TREE/（工作区原相对路径）、MANIFEST.tsv（25,416 文件，含 sha256）、DIRS.txt、EXCLUSIONS.txt、RESTORE.md

### 4.2 归档仓库（原 C:\AITOY_BACKUPS\aitoy-archive-work）
```powershell
git clone https://github.com/izzyHuCN/aitoy-archive.git
git -C aitoy-archive checkout main   # HEAD dac6cc5，tag second-generation-20261120-v1 可检出
```

### 4.3 工具链重装
- Android SDK：安装 Android Studio，或用 commandline-tools 的 sdkmanager 安装：
  sdkmanager "platform-tools" "platforms;android-34" "platforms;android-35" "platforms;android-36" "build-tools;36.0.0" "ndk;28.2.13676358" "cmake;3.22.1"
- Flutter：git clone https://github.com/flutter/flutter.git -b stable（或 ghfast 镜像），核对 3.47.5 / 6a19cca5，然后 flutter doctor
- 星优 app 源工程在 https://github.com/izzyHuCN/xingyou_app（private，master，最新 488c55f1 2026-10-24）；克隆后 flutter pub get

## 五、保留项（未删除）

- 现役工作区全部：english 源码/vendor/models/tf-card/output/reports、english\.venv、production_library、transition-20261115..20261120、harness、coordination、根文档、tools/research/hardware-review
- C:\AITOY_NEW\First_Generation（1.117 GB）与 C:\AITOY_NEW\coordination（0.335 GB）完全未动
- english\downloads\PROVENANCE.json（`babytalk.zip` 已于 2026-11-20 17:3x 由 root 删除，27,176,076 B；解压后的 vendor 模型保留）
- `english\vendor\sanoTTS…\pypkg\sanotts\__pycache__` 已于 2026-11-20 17:3x 由 root 删除（可再生成）
- 删除后复测：Second_Generation 仍有 36,163 文件 / 13.996 GB；README.md、english、production_library、transition-20261120、harness、coordination 均在

## 五A、transition-20261117 后续删除（2026-11-20 17:48，root）

- 用户确认“可以删，只要确保后续可以回档就行”。删除前生成全量清单 `deleted-20261120/DELETED_MANIFEST.tsv`（4,420 行，relative_path/bytes/sha256）。
- 实测：4,420 文件 / 6,941,046,746 B；删除后目录不存在；C: 可用 111.541 → **111.792 GB（+0.251 GB）**。
- 逻辑 6.464 GB 与实际 +0.251 GB 的差异来自 NTFS 压缩与硬链接；不要宣称释放 6.46 GB。
- 回档仍走 release `second-generation-20261120-v1` 的 tar（SHA `f4993373…8283`），解到全新空目录；详见 `POST_DELETE_VERIFY.md`。
- 三份 isolated-runtime **不删**：全量 SHA256 复核发现 001/002/003 并非完全重复（分别有 3/4 个文件不同），见 `deleted-20261120/DUPLICATE_RUNTIME_COMPARISON.json`。

## 六、候选清单（disk-cleanup 本轮未删；两支小项已由 root 删除）

| 项 | 大小 | 判断 | 理由 |
|---|---|---|---|
| transition-20261117 | 6.464 GB 逻辑 | **已删（2026-11-20 17:48，root）** | 已包含在 20261120 快照（stage\TREE 顶层含该目录），可从 GitHub 回退；删除前已生成 4,420 行 SHA256 清单；实测 C: 只 +0.251 GB（NTFS 压缩/硬链接），不是 6.46 GB |
| harness（含 en-bgm-loudness-002 984 MB 等 14 个任务目录） | 1.313 GB | 需用户确认 | 规则列为保护目录；多为 BGM/经典内容采办产物，可重建性未逐一验证 |
| english\reports 三份 en-holiday-*check-* 的 isolated-runtime | 约 229 MB（3×114.6 MB） | **不删（2026-11-20 17:48 复核）** | 全量 SHA256 对比发现并非完全重复：001 vs 002 有 3 个文件不同，001 vs 003 有 4 个文件不同；删掉会丢失历史差异证据，229 MB 不值得冒险 |
| english\downloads\babytalk.zip | 25.92 MB | **已删（2026-11-20 17:3x，root）** | 已解压到 english\vendor\babytalk-25c9a7…，PROVENANCE.json 记录 URL+sha256；实测删除 27,176,076 B |
| english\vendor\sanoTTS…\pypkg\sanotts\__pycache__ | 0.22 MB | **已删（2026-11-20 17:3x，root）** | 纯字节码缓存，可再生成 |
| transition-20261115 / 16 / 18 / 19 / 20 | 0.504 / 0.350 / 0.023 / 0.017 / 0.006 GB | 建议保留 | 规则明确 transition-20261115..20261120 不删 |
| First_Generation | 1.117 GB | 建议保留 | 规则明确不删；一代资料 |
| coordination | 0.335 GB | 建议保留 | 共享协作目录，不修改 |
| production_library | 3.325 GB | 保留 | 规则明确不删；内容资产 |
| english\tools（llvm-mingw 718 MB + 其余） | 0.819 GB | 建议保留 | 现役宿主编译工具链（llvm-mingw 为 vendor 工具，重建成本高） |
| english\.venv | 66.29 MB | 保留 | 现役测试环境 |
| tools / hardware-review / research / .dsh-vision-router | 0.377 / 0.044 / 0.022 / 0.001 GB | 建议保留 | 现役工具与资料 |

## 七、风险与未决

1. 备份快照采用硬链接去重，本地“逻辑大小”明显大于实际占用；本报告同时给出逻辑大小与实测释放，避免误读。
2. AITOY 的 mysql/models 数据在 NTFS 压缩下实际占用远小于逻辑值，故该项只释放 0.065 GB；内容已按授权整目录删除。
3. tar 不含 english/output/asr-captures 原始录音与 3 个 secret 文件——这些仍只存在于本机现役工作区，删除任何现役文件前需另行备份（本轮未动）。
4. 回退必须解压到全新空目录，不要覆盖现役工作区（RESTORE.md 要求）；回退后需重建 Python/固件环境并核对 MANIFEST.tsv。
5. 本轮未改动任何代码、未构建、未开麦克风/声卡/串口/烧录；未删除任何现役源码与文档。
6. 观测释放量含少量并发活动波动（另有一处 68 MB 的漂移），以清理前后总量差 14.551 GB 为准。
7. root 后续删除两支小项（babytalk.zip 27,176,076 B、sanotts/__pycache__），未计入 14.551 GB；其余候选未动。
8. root 于 17:48 追加删除 transition-20261117（4,420 文件 / 6,941,046,746 B 逻辑），实测仅 +0.251 GB；三份 isolated-runtime 复核后确认非完全重复，全部保留。

## 八、证据文件

- transition-20261120\cleanup-001\INVENTORY.md：删除前完整盘点与逐项核验（含 SHA256 表、git 状态）
- transition-20261120\cleanup-001\release-spotcheck\package.json：从 release 实测下载的 package.json（2,444 B，sha256 一致），可直接用于回退时核对 8 个 part
- transition-20261120\cleanup-001\POST_DELETE_VERIFY.md：transition-20261117 删除后复核、回档参数、三份 runtime 全量对比结论
- transition-20261120\cleanup-001\deleted-20261120\DELETED_MANIFEST.tsv：transition-20261117 删除前全量清单（4,420 行）
- transition-20261120\cleanup-001\deleted-20261120\DUPLICATE_RUNTIME_COMPARISON.json：三份 isolated-runtime 全量 SHA256 对比
