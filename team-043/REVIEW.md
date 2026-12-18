# 一起解决的问题 / Engineering review

同事可以任选一题。我们的主线独立继续，意见和代码走短期 PR，不要求先收集更多录音。优先级按下表。保持端侧运行，保留源数据隔离和显式确认。请勿向仓库或外部模型发送私人样本。

|问题|已经做过的实验|希望得到的具体贡献|
|---|---|---|
|1. 怎样让正确候选进入确认，又能拒绝库外话语？|[043](data/control_native_metrics.csv) 正确提议 242→335。直接放宽前三同答会在负例和历史板采多错 5 条。[044](data/044_specialist_summary.csv) 加声学保护仅再救 5 条|给出在相同误提下能覆盖更多问句的可移植规则，或反例。分析同答组规模偏差、强异答、背景声学概率。不要按题号和已知答案加分|
|2. 追问如何利用上文且不串题？|179 个新写情境里，同一文本基线对 17 个新追问原本全漏。[探索性上下文试验](text/context_trial.py) 只在上一主题明确时增加提议|先盲写一批新措辞。对每句测试正确、缺失、错误及过期上文，分开统计答组、澄清、拒绝、停止与误提。提出替代检索或更好的状态更新策略|
|3.怎样把更强的英语声学证据压进小模型？|混合 9 万步后再适配和 8 万步后再适配均为 665/800。扩宽至 80 或 96 单元的 400 步小试无净增益。单人训练和少量教师转写重排未获益|同训练预算对照多说话人短问句、音素辅助、蒸馏和强异答对比损失。说明监督来源、说话人隔离、训练总帧、显存、导出算子、Flash 和 PSRAM 增量。仅训练集用教师，推理时不要依赖它|
|4. 如何减少用户停说后的等待？|固定收满 6 秒。1.1 秒静音模拟四轮少等中位 1.88 秒，但 1.6 秒长停顿拼接会截断后半句。80 ms 右看初步有收益|给出可撤销的提前计算、有限右看、多段停顿机制或压测脚本。测量真实停说至候选及确认至首音。缓存预热、桌面计时、估计值和设备实测分列|

## How to contribute

Pick one independent experiment. The highest priority is increasing **correct confirmation proposals at unchanged false offers**, including near-domain negatives and the weakest speakers. For training, compare speaker diversity, phonetic supervision and distillation with identical evaluation partitions. For dialogue, test paraphrases with correct, missing and wrong context. For latency, try bounded lookahead and reversible early computation on long pauses.

1. Record the baseline commit, input rights, speaker/session split, seed, evaluation counts, code path and memory budget. Use private data only within its original authorization. Never publish it here.
2. Predict from permitted inputs only. A prompt index, gold answer, future turns, speaker ID or evaluation transcript must never determine the prediction. Separate development from unseen speakers. State all exclusions.
3. Report paired gains and regressions, first choice, correct and incorrect offers, abstentions, actual playback, false activations by negative set, per-speaker range, and timing boundaries. Show at least one failure. A replay is not a device measurement.
4. Submit a minimal diff, commands, aggregate CSV and limitations. Include a rollback plan. Do not commit device write commands or raw logs. No one needs to wait for another contributor.

## 结果模板

```text
baseline commit / variant / hypothesis
rights / split / speaker counts / contamination checks
train frames / optimizer / seed / budget
dataset / n / first correct / offered correct / offered wrong / clarify / retry
paired recovered / lost / worst speaker / near-domain false offers
device or host / preparation / speech-end to proposal / confirmation to first audio
flash bytes / peak internal RAM / PSRAM / unresolved failures / rollback
```
