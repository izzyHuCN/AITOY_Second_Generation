# EN-HOLIDAY-001 核心接口

现役启动入口将为 `holiday_app.py`，`run.ps1` 启动。旧 `demo.py`/实验唤醒保留历史，不是新入口。

| 模块 | 冻结前可探针接口 |
|---|---|
| `holiday_controls.py` | `ButtonDebouncer.press(button, now_ms)` / `release(button, now_ms)` / `poll(now_ms)` → 逻辑事件列表；`Controller.handle(event)` → 副作用描述列表；`Controller.snapshot()` → 状态；`silence_timeout()` 只清上下文 |
| `bounded_tts.py` | `BoundedTTS(engine).synthesize_into(text, slot, cancel)` → 真实样本数/耗时/峰值/裁剪计数；`NativeCancel.cancel()` 原生原子标志；slot是256KiB int16缓冲，无动态PCM扩容 |
| `speech_pipeline.py` | `SpeechPipeline(engine, sink, emit).start(segments, generation)` / `cancel()` / `join(timeout)`；`sink.play(slot,n,cancel)` 与 `sink.flush()`；三槽固定PCM池，生产/消费独立线程，满则背压；停止不释放仍被生产者使用的槽 |
| `content_preflight.py` | `preflight_story(path,engine)` → 按完整句/分句、实际G2P与nano时长检查后的段清单；写预检报告及文本哈希，不存整篇PCM |
| `holiday_dialogue.py` | `HolidayDialogue(card_root).route(text, now)` → 决策正文/动作/故事ID；`clear()`；状态仅holiday/topic/facet/pending_choice/last_story/轮次/时间；名称不确定先2选1 |
| `holiday_cards.py` | `validate_card(root, holiday_id)` → 校验manifest/voice/ABI/SHA；缺损明确失败 |

PCM槽固定3×262144字节，总786432字节。24kHz/16bit/mono，段上限120000样本（5秒），其余余量用于自然静音。模型/字典/原生工作区、录音缓存、声卡/DMA另计。测试中的静音计时sink、真实输出sink分别标注；任何静音跑通都不记作15分钟实播或真人通过。

接口文档是实施约定，不等于模块已完成；具体阶段看 `IMPLEMENTATION_STATUS.json`。不自动打开音频设备。
