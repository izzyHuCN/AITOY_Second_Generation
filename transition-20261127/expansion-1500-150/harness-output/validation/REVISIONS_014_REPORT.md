# 014 修订与 PC 验收报告（R2）

生成：2026-11-27 20:31 +08:00
卡片：production_library/user-test-014
修订：EN-USER-TEST-014-R2-20261127
回滚备份：build/backup-014-revisions-20261127-200946（改动前 76 个文件）

## 已落卡

- 17 篇按最小改写处理：S1112/S1131/S1143/S1147/S1152/S1153/S1157/S1159/S1160/S1163/S1167/S1171/S1174/S1180/S1251/S1284/S1286；全部重编译正文、段索引与 prepared call。
- 6 篇替换并保留原编号：S1138→The Monkey and the Weaver-bird；S1145→The Grateful Jackal；S1150→The Kadambawa Men and the Dream；S1154→The Pied Robin；S1177→The Otters and the Wolf；S1280→Why the Sun and the Moon live in the Sky。
- 故事标题/作者/译者/采集者/编者全部 ASCII 英文；S152/S162/S186 等中文副题已去除。
- 30 首音乐 title/artist 改英文；M139 call 由 Ariamaru Tomi 改为 The Invaluable，prepared key 已迁移。
- 014 内 common/holiday_expansion/{christmas,halloween}.json 为两套节日对话扩展包；运行时 english/holiday_expansion.py、english/holiday_dialogue.py 已接入，旧 4-turn groups 仍保留为基座。

## 自动验证

- validate_014.py passed=true：1500 stories / 150 music / 1650 names / 150 credits / 60 QA / 1818 prepared。
- 两个 manifest 各 4,748 个文件，content_version=EN-USER-TEST-014。
- 500 新故事 84,623 段，body_mismatch=[]；50 新音乐 335,740,750 帧，issues=[]。
- 名称路由 1650/1650、编号路由 1650/1650，bad=0。
- 总 4,751 文件 / 2,188,474,340 B / 32K 簇 2,288,287,744 B；4GB 标称余 1,811,525,660 B，32K 余 1,711,712,256 B。
- 手工核对 23 篇改写/替换：段哈希、正文切片、全文覆盖 0 问题。
- 节日 live 数据级/运行时测试：build/live_holiday_test_5.log，ALL LIVE OK（scenario→game→QA→music→stop；Christmas 与 Halloween）。

## PC 窗口

- 进程 PID 19236；窗口标题 AIToy — EN-USER-TEST-014 研发样品。
- session_id=d2d9431f871d4e9a85555a16fd8dc192。
- 启动参数：--holiday christmas --card-root ..\production_library\user-test-014 --save-asr-samples --log output\holiday-live-events.jsonl。
- ASR 采样目录：english/output/asr-captures/8c427b2adece4ac8b6a91a631227b73e。
- 事件日志：english/output/holiday-live-events.jsonl（ready 事件已确认 contract=EN-USER-TEST-014）。
- 默认入口未改，ACTIVE_CARD.json 仍是 011；本次是显式 014 验收窗口。

## 仍需人工把关

- 23 篇高风险（6 替换/17 改写/5 保留）与 32 篇中风险仍 age_review=pending；改写/替换均 listening_pending。
- 5 首替代曲及全部新增音乐为测试样品，商业授权待正式量产前处理；M138 歌词含家庭冲突/孤独意象，需人耳确认。
- 两套节日对话尚未做儿童真机 20 轮/15 分钟、弱识别回放与逐句听审。
- 未写 TF、未烧录固件、未切换默认入口、未 Git commit。
