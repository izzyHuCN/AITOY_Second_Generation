# EN-A1-030 变更计划

日期：2026-11-24
范围：只改 PC 样品的有限 Goodbye 词形、Talk 的 `byebye` 精确路由、barge-in 诊断采样；不改 ASR 模型、内容、硬件、串口、烧录，不改变 AEC 抵消行为。

## 1. 触发证据

2026-11-24 01:03–01:08 的电脑样品会话 `e4691990adfa407a879f25597638e535`：

1. BGM 中 stop/stopck、contiiu/contenu、good bye 可用；失败集中在 `stuck`、`comtainu`、`contani`、`by byay`、`bye by`、`bu bay`、`good byy`、`good byye`。
2. 故事《The Fir Tree》已启动 bargein，但用户说 stop 被转写成 `stock`，说 continue 被转写成 `d/do/dog`；故事从未进入暂停，因此故事 continue 无法验收。
3. Talk 中 `byebye` 连写没有 ASR 记录；离线 `Router.route('byebye')` 返回 fallback，而 `bye bye` 返回 control.sleep。
4. 029 没有保存 barge-in 原始麦克风、消回声后音频和对应播放参考。Codex 用模拟声卡缓冲复现了 AEC 可能选到下一段参考；现有日志无法区分错帧、端点截断和模型听错各占多少。

用户 m07671 批准 030：先补诊断，同时修 Talk 的 `byebye` 精确路由；下一轮用同一组 stop、continue、bye bye 对照静音、BGM、故事三个场景，按次记录原话并保留 raw/clean/reference。`stock`、`do`、`dog` 继续是反例。

## 2. 改动

### english/bargein.py

- `_EXTRA['Goodbye']` 增加本轮实测有限词形：`bybyay`、`byeby`、`bubay`、`goodbyy`、`goodbyye`；不加开放模糊匹配。
- `BargeInMonitor.__init__` 增加 `generation=None`、`asr_samples=None`，用于把样本归到当前故事/音乐 generation。
- `_cancel_echo(mic, capture_time)` 现在返回 `(clean_float32, reference_int16_or_None)`；按采集时间取 far，AEC 不可用或参考不足时 reference 为 None。
- `_process` 每帧保存 `(raw, clean16, reference)` 三元组；VAD 仍只用 clean。
- `_finish` 拼接 raw/clean/reference，统一截到最后 19,200 样本；记录 `raw_rms`、`clean_rms`、`reference_rms`、`duration_s`、`reference_samples`、`aec_available`；ASR 后发 `bargein_asr`，并在显式开启采样且目录存在时调用 `save_bargein`。
- 未开启 `--save-asr-samples` 时，`LocalASRSamples(None)` 不写任何文件，也不发 `bargein_diagnostic_saved`。
- `bargein_started` 增加 `asr_diagnostics` 布尔值。

### english/asr_diagnostics.py

- 增加 `bargein_counter`、`_write_pcm` 与 `save_bargein`。
- `save_bargein` 写 `bargein_NNNN_generation_G_raw.wav`、`_clean.wav`、`_reference.wav` 和同名 `.json`；manifest 包含输入/clean/reference 指标、PCM SHA256、ASR 统计、`reference_available`、`aec_available`、`recording_opt_in=true`、`local_only=true`。
- 样本上限 19,200 样本（1.2 s @16 kHz），只允许写在 `english/output/asr-captures` 下的新会话目录。

### english/holiday_runtime.py

- `_start_bargein(g)` 向 `BargeInMonitor` 传 `generation=g, asr_samples=self.asr_samples`，使诊断样本与当前播放 generation 对齐。

### english/router.py

- `SLEEP` 精确集合加入 `byebye`；`bye bye` 等既有行为不变。
- `by the way` 等普通句不得变成告别。

### english/run.ps1

- `-Check` 指向 `transition-20261121/en-a1-030/verification-tools/verify_runtime_030.py`，报告前缀改为 `en-a1-030-`。

## 3. 不变量

- 不把 `stock`、`do`、`dog` 收作命令；不开放 `ba ba`；不恢复 028 的 startswith。
- `I am listening.` 仍只是设备提示语，不是用户命令。
- 030 不改变 AEC 抵消算法；只改参考配对的结果保存，供离线归因。
- 未改 ASR 模型、内容卡、S3 固件或任何硬件配置；未打开麦克风/声卡/串口。

## 4. 验证设计

- 有限词形：5 个新 Goodbye 词形命中，`stock/do/dog/ba ba` 仍 None。
- Talk 路由：`byebye` 与 `bye bye` 都到 goodbye；`by the way` 不是 goodbye。
- AEC 配对：两个采集时刻（0.031/0.052）分别取 far marker 1/2，不能都取最新参考。
- 诊断样本：fake AEC + fake sink 下生成 raw/clean/reference 三 WAV 和 manifest，三路样本数一致；未 opt-in 时不得写文件或发 saved 事件。
- 冻结检查：`english/run.ps1 -Check` 必须 `passed=true`、`devices_opened=false`。

## 5. 真机复测卡（尚未执行）

1. 打开静音场景，说 stop / continue / bye bye，各 3 次；确认普通句不误触发。
2. 放 BGM，重复同一组命令；每次记录原话、ASR 转写、是否暂停/续播/关闭。
3. 点播一个故事，播放中重复 stop / continue；确认 stop 后故事确实进入暂停，continue 从原位置继续。
4. 开启 `--save-asr-samples` 后重复上述命令；检查 `bargein_NNNN_generation_G_raw/clean/reference.wav` 与 manifest 是否齐全。
5. 用 `stock`、`do`、`dog`、`by the way` 做负例；不得执行命令。
