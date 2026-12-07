# 旧模型实板 A/B 结果目录

Codex 把两份串口日志放这里（文件名可自定）：

- `baseline-current.log`：现役模型基线
- `candidate-old.log`：旧 8000 模型

然后运行：

```bash
cd C:\AITOY_NEW\Second_Generation
.tmp\idf55\tools\python_env\idf5.5_py3.12_env\Scripts\python.exe -I ^
  zcode-command-20261206\asr-board-ab\parse_ab_logs.py ^
  --current zcode-command-20261206\asr-board-ab\baseline-current.log ^
  --old zcode-command-20261206\asr-board-ab\candidate-old.log ^
  --out zcode-command-20261206\asr-board-ab\parsed ^
  --phrases zcode-command-20261206\asr-board-ab\phrases.txt
```

输出：

- `current.tsv` / `old.tsv`：逐句文本、错误数、`model_us`、峰值；
- `comparison.tsv`：并排对比；
- `SUMMARY.json`：模型 SHA、句数、完全一致数、总错误数。

`phrases.txt` 按实际说话顺序抄 `phrases.example.txt`；如果顺序不同，改这个文件，不改日志。

注意：

- 没有参考文本的句子（自由对话）不要硬算 WER；在 `comparison.md` 里按“意图/动作/是否可接受”人工判。
- 儿童/成人/录音播放必须分开标注，不能混成“儿童结论”。
- 回声污染（`peak_r` 高、连续采集）单独列，不算模型错误。
