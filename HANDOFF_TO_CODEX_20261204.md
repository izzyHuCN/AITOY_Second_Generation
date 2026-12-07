# 交接给 Codex：二代语音对话 r6 实测与后续（2026-12-04 15:19）

> 由 Harness 主会话（lead）交接给 Codex 03 会话。用户已要求结束本轮、转回 Codex 推进。
> 只读事实 + 已改动文件清单，不含未执行的计划。

## 一句话结论

r6 已烧入实板（SHA-256 `96369329…F3110B`），固定句缓存正常（16/16，首声 0–2 ms），
但用户实测 5 次语音全部落到 `fallback.unclear`，其中 "Play some music" 的 KWS 分数已达
`per=-2.281 cov=0.76 margin=1.000`，却被 **kws_accept 的 `per < -1.2` 判定拒绝**；
叠加 ASR 在 1.4–1.6 s 短采集上转写抖动（`llas on mu it` / `lay th my`），听感仍是"识别不到"。

## 板子当前状态

- 固件：r6（`transition-20261130\m31-full\harness\codex-dialogue\r6\m31_full.bin`，1,160,912 B，
  SHA-256 `963693293DC25F13D0C4F654A59114CAE5C1005F4666FAA5CA7E206084F3110B`）。
- 板子 15:1x 已烧录并启动，r6 正在运行；COM11（CH340，MAC a4:cb:8f:ee:26:50）。
- 串口监听已停止，COM11 空闲，Codex 可直接用。
- 本次实测日志：`transition-20261130\m31-full\harness\logs\dialogue-r6-live-20261204-1509.log`（346 行）。

## 用户在本轮的原话/诉求

- m02282（verbatim）："说music还是识别不到"
- m02597（verbatim）："先结束任务，转交codex推进，这一轮测试还是识别不到，效果很差"

## r6 改动（已编译进当前固件；文件前缀 `transition-20261130\m31-full\harness\codex-dialogue\main\`）

1. `m31_router.c`：删除缺表的 `FIXED_QA_12`，twelve-days 分支改走 `fallback.knowledge`；
   `FIXED_KNOWLEDGE` 换成表内已有的 "I do not know that yet. We can try a holiday question."；
   新增 `offer_music()`（有上次音乐则 `m31_media_next`，否则 1 号），并在媒体分支加
   `if (wants_music && (!name || !*name) && offer_music(out)) return true;`（不问 yes/no，直接播）。
2. `m31_asr_client.c/.h`：KWS `per` 改为 `llr / 匹配 span 帧数`（原按整段帧数）；
   仅 `start<=4 && cov>=0.50` 的候选参与 best/second；`yes`/`no` 标 `weak`（只记分，不替换文本）；
   日志新增 `perf`（llr/总帧）与 span。
3. `app_main.c`：`kws_accept` 门限改为 level>=2500 && cov>=0.55 && `per < -1.2 视为不合格`
   && margin>=0.45（**这里的方向在实板上表现为把好候选拒掉，见下**）；句表 `qa12`→`outside`；
   `knowledge` 换新句；新增 `FALLBACK_REPLY` + `m31_tts_text_missing()`，缺表句改播兜底句并打
   `TTS_FALLBACK`，消除静音。
4. `m31_tts.c/.h`：`g_text_missing` + `m31_tts_text_missing()`。

构建：`codex-dialogue\build-playback-consolidated.bat` → BUILD_EXIT=0，无 warning/error。
设计说明已追加在 `codex-dialogue\README.md` 的 "第五轮 r6" 段。

## r6 实测（5 次采集，全部 fallback.unclear）

| # | 采集 | 原始峰 | gain_q8 | ASR 文本 | KWS_BEST | 判定 |
|---|------|--------|---------|----------|----------|------|
| 1 | 1500 ms / voiced 860 | 1623 | 1424 | `llas on mu it` | riddle per=-1.467 cov=0.79 margin=0.133 | REJECT score |
| 2 | 1640 ms / voiced 960 | 1510 | 1357 | `lay th my` | **music per=-2.281 cov=0.76 margin=1.000** | REJECT score |
| 3 | 1420 ms / voiced 830 | 1150 | 1956 | `m` | hello per=-1.250 cov=0.61 margin=1.154 | REJECT score |
| 4 | 1620 ms / voiced 950 | 1583 | 1560 | `maya faly` | story per=-2.883 cov=0.71 margin=0.267 | REJECT score |
| 5 | 4939 ms / voiced 1190 | 1737 | 2327 | `m ro` | hello per=-0.202 cov=0.84 margin=0.330 | REJECT score |

关键日志原文（第 2 次）：

```
I (108119) m31_asr: ASR_INPUT peak=1510 rms=394 speech_rms=660 blocks=82 gain_q8=1357 samples=26240
I (108999) m31_asr: KWS_BEST name=music per=-2.281 cov=0.76 margin=1.000 span=1-16 frames=21
I (109019) m31_asr: ASR_RESULT ... text=lay th my
W (109039) m31_full: KWS_REJECT reason=score kws=play some music per=-2.281 cov=0.76 margin=1.000
I (109039) m31_full: ROUTE decision=fallback.unclear action=1 speak=I did not catch that. Please say it again.
```

第 2 次如果被 KWS 接受，路由会拿到 "play some music" → `wants_music && !name` → `offer_music()` 直接播放。

## 两个要点（供 Codex 判断，未改动）

1. **kws_accept 的 per 方向/阈值**（`app_main.c:1117`）：
   `if (k->coverage < 0.55f || k->per < -1.2f || k->margin < 0.45f)`。
   `per=llr/span`，llr≤0、越接近 0 越好；r5/r6 语料里真 near-miss 的 music 是
   `-1.03`（plays on music）、`-1.90`（lay thou muvy）、`-2.21`（le a music）、`-2.28`（r6 第 2 次），
   而正确 hello/yes 是 0.000。当前 `per < -1.2` 把这些 near-miss 全部拒掉；若阈值放到 -2.5
   第 2 次会通过（margin=1.0、cov=0.76 均满足）。风险是 hello/story 也可能被误接（第 3 次
   hello per=-1.25 会被接受）。
2. **采集只有 1.4–1.6 s**：r5 同句也是 22240–39680 samples，说明不是 r6 新引入；但 ASR 文本在
   同长度音频上从 `plays on music`（r5）抖到 `lay th my`（r6），词尾/开头被切，是"听不懂"的
   直接来源。VAD 当前：floor 180、hold 3/5、min_voiced 250 ms、silence_stop 600 ms、
   lead_keep 300 ms（r4 改的，`m31_mic.c`）。

## 可复现步骤

- 构建：workdir `...\harness\codex-dialogue`，`cmd /c build-playback-consolidated.bat`
  （idf.py -B build -D SDKCONFIG=%CD%\sdkconfig.play80，全 M31_* 宏 0），产物 `build\m31_full.bin`。
- 烧录：板子 Type-C 自动复位不生效，必须 **按住 BOOT(SW3)+点 RESET(SW1)+松开 BOOT** 进下载模式；
  然后 `esptool --chip esp32s3 -p COM11 -b 460800 --before no_reset --after no_reset write_flash
  --flash_mode dio --flash_size 16MB --flash_freq 80m 0x10000 r6\m31_full.bin`；
  不要用 `flash_id` 探测（它默认 hard_reset 会把芯片踢出下载模式）。烧完 "Staying in bootloader"，
  用户点 RESET 启动。
- 串口：`harness\serial_read.py COM11 115200 <log>`（python 用 `.tmp\idf55\tools\python_env\idf5.5_py3.12_env\Scripts\python.exe`）。

## 已确认可用的部分（勿回退）

- 固定句缓存：r6 启动 `PHRASE_WARM_DONE cached=16 of=16`（含新 `outside`/`knowledge`）；
  `PHRASE_PLAY ... first_ms=0/2`，问候/未听清/再见均即时。
- 三态灯光：r5 加的对话四相位（待机/录音/思考/说话）在 r6 保留，用户未再提灯效问题。
- 故事路径：r5 实测 `cow me a story` → 确认 → `S001.segments.jsonl`，seg1 wait=2474 ms 后
  seg2–7 全 0；r6 未改故事管线。

## 未做/约束

- 节日 20×2 条 QA 答案缺发音表，且本机无 `english/compile_library.py`/native G2P，无法重建
  `compiled_responses.json` 或 `holiday_compiled.bin`；目前靠 `TTS_FALLBACK` 兜底句避免静音。
- 未改模型/未训练（AGENTS 禁止）；未动 ES8311 PGA 硬件配置。
- 未修改 03 的根文档（README/STATUS/HANDOVER 等）；本文件是新交接文件。
