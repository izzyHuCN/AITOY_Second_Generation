# A1 上游 noisy int4 A/B（2026-11-20 19:0x）

范围：只读比较 pinned clean int4 与上游 noisy int4 在 25 条真人录音上的转写与路由结果。未改 english/ 现役文件、未开麦克风/声卡/串口/烧录。

## 1. 方法

- clean：english/models/citrinet256_int4.mmrt，SHA bdb6be064984b86af7c7ead182b2852420edaae252733264cd76f81bad0f8d47。
- noisy：english/vendor/babytalk-.../models/citrinet256_noisy_int4.mmrt，SHA 39a875c9a494efa1afc51d6be7c34564d8339ffc9752b5100d830312c5995edf，5,991,232 B。
- 引擎：同一份 host DLL（legacy profile），只替换模型路径/SHA；副本 engines_alt.py 在 noisy_ab/，不碰现役 engines.py。
- 录音：english/output/asr-captures/89373... 16 条 + a6d... 9 条 = 25 条，排除 1 条合成空录音。
- 路由：把两种转写分别送进当前 HolidayDialogue（production_library/user-test-011，christmas），比较 action/decision/id。

## 2. 转写层：有改善，也有退化

| 实际意图 | clean 转写 | noisy 转写 | 判断 |
|---|---|---|---|
| play Hotel California | play hone califonnia | tlay hun tae california | noisy 把 California 拼对，但仍不对齐 |
| play Hotel California | play hotel califonnia | play hot tel california | noisy 明显更接近 |
| play Hotel California | play honta canifuia | play hometa tanfonia | noisy 更差，路由从确认变 unclear |
| story one | story one | stary one | noisy 把首词听坏，直接播放变确认 |
| yes | yes | yas | noisy 退化；确认流程会失败 |
| what is Christmas | w christmas | w is creesmas | noisy 改善，从 unclear 变节日回答 |
| what is Christmas | wat is crez mass | what is craz s mass | noisy 退化，从节日回答变 fallback.knowledge |
| what is Christmas | wad is craz mass | what is craz s mass | noisy 退化，从节日回答变 fallback.knowledge |

## 3. 路由层：noisy 没有净收益

可判定目标的 15 条媒体请求：

| 指标 | clean int4 | noisy int4 |
|---|---:|---:|
| 直接播对 | 4 | 3 |
| 只进确认（未直接播） | 7 | 8 |
| unclear | 4 | 4 |

- clean 直接播对：story one→S001、track one→M001、track eighty one→M081、play the peach boy→S010。
- noisy 直接播对：track one→M001、track eighty one→M081、play the peach boy→S010；story one 因 stary one 降级为确认。
- Hotel California 5 条：clean 5 条全进确认；noisy 4 条进确认、1 条（play hometa tanfonia）变 unclear。
- 标题类：play a fair tree、play de lito match grow、play the peach boy 两条模型都能进确认/直接播；noisy 没有额外救回。

可判定目标的 8 条节日问答：

| 指标 | clean int4 | noisy int4 |
|---|---:|---:|
| 正确走节日回答 | 7 | 6 |
| fallback/不答 | 1 | 2 |

确认词：

- clean yes → media.confirmed M043。
- noisy yas → fallback.unclear，确认流程失败。
- 同一确认状态下，yas 不会被当成 yes；这不是路由问题，是模型把高频短词听坏。

## 4. 结论

当前这批 25 条真人录音上，不换 noisy int4。理由：

1. 直接播对 4→3，节日问答 7→6，确认词 yes→yas 直接坏掉；净收益为负。
2. noisy 的公开收益来自“板载噪声/远场”数据；这批录音 SNR 约 65–77 dB、近讲、近乎数字静音，属于 clean 域，clean int4 本来就更匹配。
3. noisy 对 Hotel California 的拼写有改善，但标题匹配层已经能把多数变体送进确认；真正缺的是“确认词稳定”和“数字词不丢”，不是更多音近拼写。
4. 因此 A1 的下一杠杆仍是：域内词表/偏置、受限语法、确认词稳健性；不是换 noisy 权重。

## 5. 后续

- 等 A2 的 CHILDES-Aligned/CSLU/MyST 到位后，在真实噪声/远场/儿童数据上重跑同一 A/B；那时 noisy 才可能翻身。
- 如果以后要试 noisy，先补三件事：yes/no 闭集稳健性、story one 类短句、Hotel California 类专名；三项不过就不进固件。
- 本报告不构成模型替换决定；现役仍是 clean int4。

## 6. 产物

- run_ab.py、engines_alt.py、route_ab.py、yes_probe.py
- ab_26.json、AB_26.md、route_ab.json
- 本报告
