# 二代音色试听包（2026-11-20）

## 文件

- `AB_ALL_e12_then_heart.mp3`：推荐先听。每句先 e12，后 heart，句间 0.5 秒；全长约 23.8 秒。
- `AB_1_hello.mp3` / `AB_2_story.mp3` / `AB_3_command.mp3`：单句 A/B。
- `e12nano_1..3.mp3`：现用 `en_us_e12nano`。
- `heartnano_1..3.mp3`：候选 `heart-nano / en_us_e13b`。
- `listen.html`：本地试听页，直接双击打开。

## 顺序

1. Hello! I am ready to chat.
2. Once upon a time, a little lantern lit up the winter night.
3. Let's play a story. Say: play Hotel California.

## 事实边界

- 两个音色都是 24 kHz、16-bit；e12 与 heart 时长几乎相同。
- heart 谱质心略高（更亮）、RMS 略低；主观听感需用户判断。
- heart-nano 尚未在 ESP32-S3 上实测 RTF、corr、PSRAM/flash 布局；本包只证明“声音不同、可试听”，不证明可量产。
