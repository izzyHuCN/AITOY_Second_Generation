# 二代 3.1 TF 卡选项与必备参数

日期：2026-11-20
适用：CARD1，4-bit SDIO，ESP32-S3-WROOM-1U-N16R8；FAT32 文件系统。

## 结论

**`microSDHC 4GB Class10 U1 FAT32` 不是唯一选择，它是“最低容量 + 验收基线”。**

项目合同（`transition-20261119/software-program/M31_BOARD_SOFTWARE_CONTRACT.md:126`）写的是：**FAT32，最低 4GB，兼容 8/16GB；簇大小 32KB（4GB 卡默认 4KB，可接受）**。

因此可选：

| 方案 | 容量 | 定位 | 说明 |
|---|---|---|---|
| microSDHC 4GB Class10 U1 | 4GB | 验收基线/最低配 | 与 BOM 评审、测试清单完全对齐；当前内容约 1.4–1.5GB，余量 >2GB |
| microSDHC 8GB Class10 U1/U3 | 8GB | **主力推荐** | 同 FAT32，容量更宽裕；项目明确兼容 |
| microSDHC 16GB Class10 U1/U3 | 16GB | 宽裕/多语音包 | 项目明确兼容；仍要 FAT32，不要 exFAT |
| microSDHC 32GB Class10 U1/U3/A1 | 32GB | 上限/高耐久 | SDHC 最大 32GB；需手动格 FAT32（Windows 可能不允许 >32GB 格 FAT32，用 guiformat/Rufus） |
| microSDXC 64GB+ | 64GB+ | **不推荐** | 默认 exFAT/GPT，ESP32 FATFS 默认不认；容量也用不到 |

## 必备参数（缺一不可）

1. **microSDHC**：容量 4–32GB，卡面/包装写 `microSDHC`；不要 `microSDXC`。
2. **FAT32 + MBR**：不要 exFAT、不要 GPT。
3. **簇大小 32KB 优先**；4GB 卡默认 4KB 也可接受（合同明确）。
4. **Class10 / U1 起步**；U3、A1、A2 更好但非必需。
5. **3.3V 标准 microSD**（所有 microSD 都是 3.3V，不需要特别买“3.3V 版”）。
6. **容量 ≥4GB**；推荐 8GB 或 16GB。
7. **工业级宽温（-25~85℃）或高耐久（High Endurance）**：不是功能必需，但儿童产品反复插拔/断电/夏天车内更稳。
8. **正品 + 同批同型号**：测试卡 3 张最好同品牌同型号，避免把卡差异当成固件问题。

## 不必需/不要被营销带走

- 不需要 UHS-II、V30、V60、A2；音频码率只有 128kbps 级，Class10 远够。
- 不需要 64GB/128GB；当前内容 1.4–1.5GB，4GB 都富余。
- 不要买“扩容卡/低价杂牌”；到手先 `h2testw` 全盘校验。
- 不要用 exFAT 省事；ESP32 端默认 FATFS 不挂 exFAT。

## 可搜索的型号族/关键词

**4GB（验收基线）**
- `工业级 microSDHC 4GB Class10 U1 FAT32 宽温`
- `SanDisk Industrial microSD 4GB SDSDQAF3-004G`（型号供参考，以实物为准）
- `Kingston Industrial microSD 4GB SDCIT`（型号供参考）

**8GB（主力推荐）**
- `工业级 microSDHC 8GB Class10 U1 FAT32`
- `SanDisk Industrial microSDHC 8GB SDSDQAF3-008G`
- `Kingston Industrial microSDHC 8GB SDCIT2/8GB`

**16GB（宽裕）**
- `工业级 microSDHC 16GB Class10 U1 FAT32`
- `SanDisk Industrial microSDHC 16GB SDSDQAF3-016G`
- `Kingston Industrial microSDHC 16GB SDCIT2/16GB`

**32GB（高耐久，需格 FAT32）**
- `Samsung PRO Endurance 32GB microSDHC`
- `SanDisk High Endurance 32GB microSDHC`
- `高耐久 microSDHC 32GB FAT32 Class10`

**低成本样机**
- `Transcend microSDHC 4GB Class10`
- `SanDisk Ultra microSDHC 8GB Class10`

## 到手 1 分钟核验

1. 卡面写 `microSDHC`，不是 `microSDXC`。
2. 电脑格式化：FAT32、MBR；4GB 卡默认 4KB 簇可接受，8/16GB 建议 32KB。
3. `h2testw` 全盘写入+校验，确认不是扩容卡。
4. 插板前备份内容；插拔确认能弹到位、不卡。
5. 实板测试：读 200 次 + 断电 50 次 + 满容量播放，卡错误不自动格式化、不崩。

## 采购建议

- **验收/送测**：4GB 工业级 ×3（严格对齐测试清单）。
- **日常开发/主力**：8GB 工业级 ×3（更宽裕，价格通常接近）。
- **要放多套语音包/长期日志**：16GB ×2。
- **不建议**为了“保险”买 64GB+；兼容性和格式麻烦大于收益。
