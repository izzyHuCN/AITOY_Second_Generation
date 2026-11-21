# A2 现有数据获取执行手册

状态：等待用户完成 LDC / TalkBank 注册（2026-11-20 18:55）
范围：只获取“现有美国英语儿童数据”，不再组织自采。所有数据只落本机，不上传云盘/在线训练 API。

## 0. 注册网址

### LDC（MyST、CSLU Kids、CMU Kids）
- 注册：https://catalog.ldc.upenn.edu/signup
- 登录：https://catalog.ldc.upenn.edu/login
- MyST 商品页：https://catalog.ldc.upenn.edu/LDC2021S05
- CSLU Kids 商品页：https://catalog.ldc.upenn.edu/LDC2007S18
- CMU Kids 商品页：https://catalog.ldc.upenn.edu/LDC97S63

注册后先确认：
1. 账号能登录；
2. MyST 结账页仍显示 $0.00；
3. 能下载 MyST 的 README/协议；
4. 不需要机构邮箱也能下单（若被拦住，先联系 LDC 客服，不要改用别人账号）。

### TalkBank（CHILDES-Aligned）
- 主页：https://talkbank.org
- 注册方式：打开主页，点右上角绿色按钮，选 New User，填邮箱和密码，收确认邮件。
- 数据访问级别：https://talkbank.org/0share/access.html
- Ground Rules：https://talkbank.org/0share/rules.html
- CHILDES-Aligned 说明页：https://talkbank.org/childes/access/Derived/CHILDES-Aligned.html

注册后先确认：
1. 邮箱已确认，能登录；
2. 已读 Ground Rules（CC BY-NC-SA、不得再分发、不得进商业产品、不得上传到会保留数据的云服务）；
3. 能打开 CHILDES-Aligned 页面；
4. 先只下 metadata，不要直接下 45GB 音频。

## 1. MyST（LDC2021S05）

- 目标：拿 473h 全量或至少 train/dev/test 划分与转写。
- 下单时选 Non-Member；若结账页显示 $0.00，按页面提示签 MyST 协议。
- 下载后先核对：
  - 顶层目录/文件数与 README 一致；
  - 是否有 train/dev/test 划分；
  - 转写文件扩展名、编码、是否按 speaker 分目录；
  - 102,433 条有词级转写的清单是否单独给出。
- 先做 20 条抽检：音频可播、转写对齐、采样率 16k、无损坏。

## 2. CHILDES-Aligned（TalkBank）

- 先下 metadata：https://media.talkbank.org/childes/0extra/CHILDES-Aligned-metadata.zip
- 音频（确认需要后再下）：https://media.talkbank.org/childes/0extra/CHILDES-Aligned-audio.zip
- 解压后先看字段：至少要有 child_age、corpus、session、clip/utterance、transcript、audio 路径。
- 统计：
  1. 6–9 岁 clips / hours；
  2. Eng-NA corpus 的 clips / hours；
  3. 6–9 岁且 Eng-NA 的交集；
  4. 按 corpus 的时长分布，防止某一两个语料占绝大多数。
- 只下交集需要的音频；若 45GB 全下，先确认磁盘（当前 C: 约 117GB 空闲，够但不要浪费）。
- 许可红线：CC BY-NC-SA 4.0；只进 research 分支；含该数据的权重不得进商业产品；不得再分发音频/转写；不得上传到会保留数据的云服务。

## 3. CSLU Kids（LDC2007S18）

- 价格目标：非会员 $150；若页面变化，先记录实际价格再决定。
- 优先要 K–3/4（约 5–9 岁）子集；到货后核对 speaker 表/年龄表。
- 用途：6–9 岁声学覆盖 + 留出测试；不要把它当自然对话数据。

## 4. CMU Kids（LDC97S63，可选）

- 非会员 $500 / Reduced $250；只在预算允许时买。
- 用途：6–9 岁朗读评估/小规模适配；不投入大规模训练。

## 5. 本机目录与命名

建议落盘到：

transition-20261120/asr-a-002/data/
  myst/
  childes-aligned/
    metadata/
    audio/
  cslu-kids/
  cmu-kids/
  manifests/
    SHA256.tsv
    SOURCE.json

规则：
- 不把数据放进 git；不提交音频/转写。
- 每个压缩包下载后立刻记 SHA256、大小、下载时间、来源 URL。
- 解压后保留原始压缩包，不覆盖。
- 文件名不要改；筛选结果另存为 manifest，不改源文件。

## 6. 训练环境（必须先解决）

本机检查结果（2026-11-20）：
- C: 空闲约 117GB；
- 未发现 nvidia-smi，即当前没有可用 NVIDIA GPU；
- 全局 python 不在 PATH，项目内有 english/.venv/Scripts/python.exe。

这意味着：473h 级别的 BabyTalk 微调不能直接在本机 CPU 上做。可选路径：
1. 本机加装 NVIDIA GPU（最干净，数据不出本机）；
2. 用可断网/不保留数据的临时 GPU 环境（需先核对 MyST/TalkBank 条款，不能把 NC-SA 数据传到会保留数据的云服务）；
3. 先只用 CHILDES-Aligned 的 6–9 岁子集做小规模适配，降低算力需求；
4. 先做数据筛选/基线评估，训练环境另定。

在训练环境确定前，不启动全量微调；可以先做数据统计、抽检、基线 WER。

## 7. 完成标准

- [ ] LDC 账号可登录
- [ ] MyST 下单/协议完成，文件到位
- [ ] TalkBank 账号可登录，Ground Rules 已读
- [ ] CHILDES-Aligned metadata 到位并完成 6–9/Eng-NA 统计
- [ ] CSLU Kids 下单/到位（若预算批准）
- [ ] 所有下载有 SHA256 与来源记录
- [ ] 训练环境方案确定
- [ ] 基线 WER 脚本可在本机跑通

## 8. 回传给我时只需要

- 注册是否成功（是/否）；
- 下载落在哪个目录；
- 是否有报错截图/错误文本；
- 不要发账号密码、不要发协议里的个人信息。
