# 英文电脑Demo：真人20轮体验记录

本表用于真正麦克风交互，不是ASR固定指令注册表。先说“Hello Buddy”；看到active并听到应答后逐句说。每轮检查屏幕上的实际转写、回答与声音，等待播报完成再继续。可自行自然改述；不要求一字不差。电脑语音成功不代表S3或TF实卡已验收。

1. What is your name?
2. Are you a real person?
3. How are you?
4. I am happy today.
5. I am not sad.
6. Can you comfort my mom?
7. I wish Dad would comfort me.
8. I will learn to ride a bike next week.
9. You are amazing!
10. What is the Sun?
11. What is the Moon?
12. Why is Mars red?
13. How many legs does a spider have?
14. Are whales fish?
15. Can penguins fly?
16. What does addition mean?
17. What is two times sixteen?
18. Don't calculate two times sixteen.
19. Can you build a spaceship?
20. Thank you, Buddy.

随后额外测试“Goodbye”回到待机，再说Hello Buddy能重新开始。播报中按Space/Esc应取消且无余音；按Q退出。不会用语音抢话作本轮放行条件。

重点看：没有凭空说你之前难过、没有把妈妈当自己、没有把愿望当已发生、没有把夸玩偶当求安慰、没有对否定算式计算、未知能力诚实回应。若ASR听错，记为ASR错误，不强行归咎于检索或用正确文本注入抹掉。

本地开启Log20Turns只记录转写/决策/时延，不保存麦克风原始音频、不上传GitHub；只供本轮人工验收。未由真人完成，不标20轮通过。
