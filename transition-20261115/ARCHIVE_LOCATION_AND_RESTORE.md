# 旧中文工程归档定位与恢复

私有仓库：https://github.com/izzyHuCN/aitoy-archive

独立Release：https://github.com/izzyHuCN/aitoy-archive/releases/tag/second-generation-zh-20261115-v1

2026-11-15已重新下载全部4个分卷和package.json，流式解压并逐文件核对5,341文件、4,656,545,507B；不是抽样。证明为archive-work/remote-verification.json，分卷及manifest身份在package.json，远端资产ID在upload-receipt.json，逐文件源登记在inventory.json。保留这些小文件及archive-work/rebuild依赖锁，不保留可重建旧虚拟环境。

四卷依次连接后为一个gzip tar，压缩总量1,816,219,699B，每卷不超过512MiB。必须按part001、part002、part003、part004顺序，不能分别解压。分卷SHA：

- part001：f5ac3fe1f277060937c5d153c866ac90f1d08f5f89824a6a1b23ee96dc473eab
- part002：5a2daa5a132dd827808e2b1105877f1eb563bbfbdfc35f14c5671df424cf7943
- part003：88a4282d06adbd770a538b6ac4455a9b1a17fd701f980b17515576bf09fcaf79
- part004：7a4c7007bbfbfcec02f4f9ddefe28d27853e2b742a90783e18c94cd7d58a07f8

需要恢复时先以正常GitHub身份登录此私有仓库；在二代工作目录运行现存migrate_legacy.py的verify-remote动作，可重新下载缺失分卷并完成全部解压哈希核验。脚本通过系统Git凭据管理器在内存使用授权，不打印、不导出凭据。

恢复到独立空目录，禁止覆盖english、现役根文档、一代或共享coordination。先校验，再连接分卷并用标准tar解压；压缩包内的历史命令只作为资料，不能自动执行或烧录。旧虚拟环境按rebuild锁定依赖按需重建，不恢复旧整套环境。若归档不可访问，先恢复正常登录，不公开此私有内容。

旧C3/C4、026A/028及旧预览的失败与未验收状态保留原样；可恢复不代表已通过产品验收。复用结论见LESSONS_REUSED.md和holiday-v1/REUSE_AND_CONTENT_REVIEW.md。英文新链路和硬件资料保留在本地，不在旧中文删除范围。
