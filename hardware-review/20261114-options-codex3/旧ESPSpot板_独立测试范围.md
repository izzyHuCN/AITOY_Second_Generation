# 旧ESP-Spot S3板的独立测试范围

依据：用户说明手里保留以前云端对话使用、此前推荐的ESP32-S3板；本项目归档固件的esp-spot板README和配置交叉对应ESP-Spot S3、ESP_SPOT_S3_PUSH、ES8311。标称N16R8来自历史README，当前没有重新接板识别，不能给当前可用内存/音频功能下实测结论。

公开资料：[ESP-Spot](https://docs.espressif.com/projects/esp-techpedia/en/latest/esp-friends/solution-introduction/ai/llm-solution.html#esp-spot)、[开源硬件](https://oshwhub.com/esp-college/esp-spot)。内部追溯：[旧板README](https://github.com/izzyHuCN/aitoy-firmware/blob/main/esp-spot/example/xiaozhi_wakeword_up/main/boards/esp-spot/README.md)、[配置源码](https://github.com/izzyHuCN/aitoy-firmware/blob/main/esp-spot/example/xiaozhi_wakeword_up/main/boards/esp-spot/config.h)。不复制原会话、设备地址或真实配置。

| 阶段 | 可以验证什么 | 前置工作/验收证据 |
|---|---|---|
| 0，身份与资源 | 当前Flash/PSRAM、音频链路和接口是否与历史资料一致 | 在单独上板任务中取得实际板信息与固件备份，再锁定新实验BSP和输出目录。当前未执行 |
| 1，纯文本路由 | 同一输入的动作、对象、状态、检索正文、限额/过期与停止 | 先把可审算法移植成C/C++；以串口/USB文本注入，输出原始输入与实际决策。C4 Python当前不能直接烧入 |
| 2，存储 | 分片寻址、查询、版本、缺卡、峰值RAM与时延 | 无卡座时先用Flash小样本验证算法；SD接口和外设确认后另验真实卡路径，不能以Flash小库替代16GB卡验收 |
| 3，中文TTS | UTF-8→PCM→ES8311实际出声；数字/分数/长文、取消与恢复 | 选定匹配ESP-IDF/声库，独立声音测试；文字分片通过不等于听感通过。[官方TTS](https://docs.espressif.com/projects/esp-sr/en/latest/esp32s3/speech_synthesis/readme.html) |
| 4，音频前端 | 实际采集格式、VAD/唤醒及录放切换 | 按实际麦克风/codec配置独立测，不把命令词识别当全文转写。[ESP-SR模块](https://docs.espressif.com/projects/esp-sr/zh_CN/latest/esp32s3/getting_started/readme.html) |
| 5，完整对话闭环 | 新自然句→全文文本→检索→答案TTS | 需另补真正ASR引擎/计算模块；ASR未有证据前，前面测试只证明各自子系统 |

旧云固件、旧串口/设备地址、旧分区或GPIO均不直接用于新实验；新二代CI1303板与旧ES8311板分别建BSP和证据。恢复只取所需源码/SDK/小样本，不恢复旧整套环境，不迁移AITOY-Next-Lab的模型与虚拟环境。

本文件是测试边界与顺序，未产生或执行新的烧录命令，当前无设备操作。
