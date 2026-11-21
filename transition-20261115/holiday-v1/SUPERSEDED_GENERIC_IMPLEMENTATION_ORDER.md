# 2026-11-15 英文BabyTalk转向：已获用户实施授权

用户明确要求实施已讨论的完整计划。产品先英文、6—9岁、完全离线；主线BabyTalk原生C/ESP-IDF组件、英文文本库和nano真实TTS，不再推进中文C4验收/扩库。今天先电脑真实ASR→检索→nano，非实板Demo；唤醒词Hello Buddy、连续半双工、20秒无输入退回待机、句末1.2秒静音、最长8秒、键盘取消。

## 唯一写入归属

- 本主会话：仅负责二代现役主入口/协作/交接、transition-20261115、GitHub归档/独立审查、Harness任务单、最后的删除。不得改03的english目录。
- 03会话（01a1d833-6f33-7592-ab73-df8f8240a2f5）：唯一写入english/；负责所有宿主C适配、模型/工具获取、英文24问点/检索/会话/音频与启动入口/检查。只读此前所有目录，不写根STATUS/AGENTS/HANDOVER，也不动归档。旧源码/报告不得修改。
- Harness仍由用户手动代转，只执行本主会话冻结的迁移盘点/打包/哈希脚本，唯一输出harness/en-migration-001；不得修算法/期望，不自行删源目录或联系用户外第三方。

## 03的实施边界

固定BabyTalk 25c9a73b1d54a48b649b781572ac37fdad761d80、sanoTTS 18e26b2b365bff41d211e516b0760021451438f1。用同源C的stt_core、MMRT、CTC及nano和词典；只适配平台内存/计时/音频/符号导出。不用云ASR、Whisper、系统TTS、固定转写或固定音频替代。可下载本任务必要的两个上游源码、约6MB预量化ASR模型、nano约0.34MB及词典、宿主工具和独立Python环境；不得复制AITOY-Next-Lab或恢复大模型/旧完整环境，不训练。

已定位LLVM-MinGW 20261104的Windows UCRT x86_64便携工具链，官方mstorsjo/llvm-mingw release，约191MB；MSVC也已存在但上游用了GNU C属性，优先便携LLVM，放english/tools内。Python基座C:/Users/26922/.local/bin/python3.12.exe，独立english/.venv。宿主音频用sounddevice；WAV优先标准库，NumPy仅确有需要时装，不恢复Torch。Windows默认录放设备可配置，默认不存真实用户录音。

模型必须实际工作后再交付；TTS在BabyTalk未传SANOTTS_SRC时是返回-4的stub，不能漏编。默认nano实际lineage是en_us_e12nano（294642参数），不是上游网页heartnano（en_us_e13b）；可查pinned esphome/components/sanotts/sanotts_model_data.h。当前S3开箱只有nano，heart/heart4是P4范围。模型/权重/许可记录，非商业限制不作为本轮技术淘汰门槛。

本地source资料在research/english-s3-20261114，Git源哈希33份核对通过。当前旧目录会被归档删除，不能让english依赖harness旧venv、Chinese库或work/codex路径。

## Demo接口与验收

英文库24问点，每点3问法，分身份礼貌、日常交流、情绪陪伴、太空、动物、基础数学，答案1—2短句。固定控制/对象/否定/引述/愿望优先于知识检索；未知拒识不强制top1。数据放english/tf-card逻辑目录（UTF-8原文/回答ID/独立索引），电脑目录不称真实TF。可复用中文C4的机制和反例，不继承中文正则/旧层叠路由，不宣传未实现故事/游戏。算术仅完整受限单步，拒绝引述/否定/复合截算。

提供一键run.ps1，真实麦克风唤醒后连续对话。播报时暂停录音避免回授，支持键盘取消。显示实际转写、决策/answer_id/实际正文、ASR/检索/TTS分阶段耗时。运行时无网络；缺模型/库/音频设备要明确失败，不能静默换引擎。先真实预录WAV重放测试，再真人20轮（无用户真实交互时该项必须pending，禁止用合成音/夹具充数）。CLI文本注入只用于文本测试，不称ASR。给任意新文字合成nano WAV并试听。

03写english/IMPLEMENTATION_STATUS.json，持续记录阶段、源哈希、命令/失败/下一步；结束给出准确启动命令、实际通过/未通过项、模型与音色身份、是否需要用户进行20轮。主会话用该文件和wait_threads读取进展，不并发写english。

## 归档与删除硬条件

私有izzyHuCN/aitoy-archive版本second-generation-zh-20261115-v1。旧中文/旧实验保持原样打包，分卷≤512MiB，经上传后重新下载、完整流式逐文件/分卷SHA校验并确认英文独立性后才删本地。旧venv保留依赖/重建说明，不当源码上传；真实配置/凭据/原始会话遵守既有加密边界，不上传明文。无可用GitHub身份则保留源文件并请求完成正常登录，不提取/打印密钥。不可因归档失败阻断Demo。

只处理Second_Generation，不动一代/共享coordination/旧训练真源/应用原始会话存储。没有正式归档核验前，任何工具都不能删除旧目录。
