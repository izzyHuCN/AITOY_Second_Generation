# 二代源码与文档 GitHub 备份说明

本仓库是 `C:\AITOY_NEW\Second_Generation` 的源码/文档快照，不包含大体积二进制。

## 已纳入

- 顶层项目文档：README、HANDOVER、STATUS、SOFTWARE_MASTER_PLAN、交接与 Harness 任务
- `english/` 的可执行源码、检查脚本、native 源文件、配置和小型 JSON 元数据
- `transition-20261121/`（A1a 方案、补丁、验证记录）
- `transition-20261120/en-match-024/`（当前冻结基线验证器）
- `transition-20261120/gpu-rental/A2_OCSC_REPORT.md`
- `transition-20261119/` 的软件/硬件复核文档与源码
- `reports/`、`research/` 的文档
- `production_library/` 的文本/索引元数据（不含 WAV）

## 明确排除（本地保留或另处归档）

- `english/vendor/`：pinned BabyTalk/SanoTTS 原件，245 MB；按文档固定 commit 从上游恢复
- `english/tools/`：编译/音频工具链，819 MB
- `english/output/`：真机 ASR 采样、构建输出
- `english/reports/`：历史冻结副本
- `transition-20261115/`、`transition-20261116/` 的历史 baseline 与 venv
- `transition-20261120/gpu-rental/upload/field.tar.gz`：2.16 GB 训练数据
- `transition-20261120/asr-a-002/data/`、`production_library/**/*.wav`、模型/固件二进制
- 任何密钥、cookie、原始会话、浏览器 profile

这些大文件如要异地备份，应使用 GitHub Release/LFS 或独立归档仓库，不应塞进普通 git 历史。

## 恢复

1. 克隆本仓库。
2. 按 `README.md`、`HANDOVER.md`、`STATUS.md` 与 `transition-20261121/a1-grammar-001/A1_GRAMMAR_PLAN.md` 安装依赖。
3. 从各自上游/归档恢复 vendor、tools、音频与模型；不要用本仓库的缺失目录判断项目不完整。
