# EN-HOLIDAY-001 独立验收分层

主会话维护；工程自测、机械复跑、内容签字、人工听审、真人20轮、实板各自判定。任何一项pending都不得改成总体样品无问题。

## A 工程与状态（可静音执行）

1. 按下不足30ms不触发；999ms短、1000/1001ms长；长按松开无短事件，重复keydown不再次触发。Talk关闭时短按不开始监听。
2. 音乐中TalkLong停止音乐并启用对话，TalkLong关闭不自动恢复；对话中MusicShort停语音/退出对话并开始音乐。MusicLong不能意外关闭已启用对话。
3. 对话开启后不要求Hello Buddy；20秒只清待选和主题上下文、不关对话；8秒超长不截取使用；明确goodbye关闭。
4. 取消时generation改变，旧TTS/ASR完成回调不入队、不重新播放；合成回调及时退出，未退出前不可并用ASR共享计算区或释放使用中的槽。
5. 3×256KiB PCM上限实际约束生产者，满池背压；失败/超限不挤占未播放槽；释放后复用，不随故事篇数增长。记录Python/C复制及工作区，不仅数组长度。
6. 每段的源文映射完整覆盖规范化文本，哈希/顺序/停顿正确，无重复/缺字。OOV或drop阻止入包；禁止为了词典通过静默删词。
7. 两段ready开播；短文全部ready后播。完整生成时序与播放截止时间可复核；模拟调度证明不能记成实播。慢生产者必须真实出现等待或失败，不能凭空补ready音频。
8. 两种SKU不串节日；缺文件、路径穿越、绝对路径、错voice/ABI、数据哈希损坏清楚失败。拒绝静默用另一节日/音色补缺。

## B 新的正文挑战（冻结交付后独立执行）

- 先问一个节日，再问“When is it?”、“What do people do?”、“Does everyone celebrate it?”；回答保留对象，明确部分家庭/地区差异。
- “I like Christmas. My sister likes Halloween.”后追问日期，不应随便猜唯一对象；可澄清。
- “Don't tell a story. Tell me when Halloween is.”不得开始故事；“My teacher said stop.”不得执行停止。
- “I want a story, but not that one.”、“Another one, please.”、“Can I hear the first one again?”动作、去重和选择分别处理。
- 不存在的故事名不得强行选近似；用户否定候选后不反复播同篇。主题外问题不能每次同一句机械兜底，也不能随机切状态。
- “I was sad yesterday. I'm happy now.”不能继续当下难过安慰；“Can you cheer my sister up?”与“Can you cheer me up?”不能错对象。
- 听故事后夸奖/感谢不得清掉故事引用；明确问基础算术则换题，不继续故事分支。

## C 真正音频与物理环境

15分钟连续真实音频输出：段号完整、无非预期underflow、无截字/音量跳变；1小时反复切换监测内存趋势/错误恢复。停止实际可听输出目标150ms，记录最差值及测量方法，不能只测按钮函数耗时。
真人>=20轮、至少18轮完成预定交互、控制停止0错；真实ASR/正文/阶段耗时留证据；默认不保存录音。没有用户参与保持pending。
S3上同时读TF/推理/I2S时测prepare RTF、最低水位、峰值/最大连续空闲块、任务栈、看门狗和欠载。目标平均RTF<=0.5，持续>=1失败。电脑延迟/声卡输出不替代实板。
