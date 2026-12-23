# -*- coding: utf-8 -*-
"""Finalize G tables: updated coverage, roots coverage, rejected list, near-diff table.
Run after build_g.py and near_check.py:  python -B 093/G/export/finalize_g.py
"""
import csv, re, sys, io, json, collections
from pathlib import Path

G = Path(__file__).resolve().parents[1]
D0 = G.parents[1]
E = G / "export"
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

def load(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def save(p, rows, fields=None):
    fields = fields or list(rows[0].keys())
    with p.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)

new = load(E / "input.csv")
old = load(D0 / "092" / "content" / "combined.csv")
cov = load(E / "coverage.csv")

# 1) coverage.csv with actual counts and root distribution
by_scene = collections.defaultdict(list)
for r in new: by_scene[r["scene"]].append(r)
cov2 = []
for c in cov:
    rs = by_scene.get(c["scene"], [])
    roots = collections.Counter(r["root"] for r in rs)
    kws = len({r["keyword"] for r in rs})
    cov2.append(dict(scene=c["scene"], batch=c["batch"], priority_tier=c["priority_tier"],
                     priority_need=c["priority_need"], planned_count=c["planned_count"], actual_count=len(rs),
                     root_words="; ".join(f"{k}({v})" for k, v in roots.most_common()),
                     keyword_count=kws, old_reference_scenes=c["old_reference_scenes"], gap_note=c["gap_note"]))
save(E / "coverage.csv", cov2)

# 2) roots coverage (root vocabulary reused from 092 life domain)
old_life = [r for r in old if r["domain"] == "生活与情绪"]
old_root_rows = collections.Counter(r["root"] for r in old_life)
old_tok_docs = collections.Counter()
for r in old:
    old_tok_docs.update(set(re.findall(r"[a-z]+", r["question"].lower())))
root_scenes = collections.defaultdict(set)
root_new = collections.Counter()
for r in new:
    root_new[r["root"]] += 1; root_scenes[r["root"]].add(r["scene"])
rc = []
for root, cnt in root_new.most_common():
    rc.append(dict(root=root, new_count=cnt, new_scenes="; ".join(sorted(root_scenes[root])),
                   old_092_life_root_rows=old_root_rows.get(root, 0),
                   old_092_all_question_token_docs=old_tok_docs.get(root, 0)))
save(E / "roots_coverage.csv", rc)

# 3) rejected.csv (draft candidates rejected during similarity/pattern revision)
# (question, answer, reason, nearest_ref, replacement_question)
REJ = [
("I'm too excited to sleep.", "Do a quiet stretch and think of a slow story.", "与 092 问题规范化完全相同（Q00034），可互换，替换", "Q00034", "I'm still excited and can't sleep."),
("My zipper is stuck.", "Ask a grown-up to help fix it carefully.", "与 092 L089118 问题完全相同，替换", "L089118", "I need help tying my shoelaces."),
("I feel like crying.", "It's okay to cry. Ask someone for a cozy hug.", "与 092 E0900132（in class）近义，改为具体的生朋友气场景", "E0900132", "My friend got me in trouble and I'm mad."),
("We moved and I miss my room.", "Decorate your new room with one favorite thing.", "与 092 E0910022 We moved and I miss my tree 句架近同，替换", "E0910022", "My new room is smaller than my old one."),
("It's time to say goodbye to my friend.", "Say thanks for having me, and wave at the door.", "与 092 Q00005 Time to say goodbye 过近，替换为具体接人场景", "Q00005", "My friend's mom is here to pick them up."),
("I wasn't picked for the team today.", "That hurts. Tell a grown-up, and keep practicing your skills.", "与 092 E0901181 My friend wasn't picked for the team 过近，替换", "E0901181", "My classmate moved away today."),
("I lost my library book.", "Tell the librarian and ask how to find or replace it.", "与 092 E0900530 I lost my library card 过近，替换", "E0900530", "I left my book at my friend's house."),
("I can't find my classroom.", "Ask a teacher or office helper to show you the way.", "与 092 E0900363 How do I find my classroom? 近重复，替换", "E0900363", "I don't know which hallway my class is in."),
("My tower fell down again.", "That's frustrating. Look at which block made it wobble.", "与 092 E0900801 My tower fell again 近重复，替换", "E0900801", "I'm sad. The waves washed away my sandcastle."),
("My class has a new morning routine.", "Check the schedule and ask what comes first.", "与 092 E0910107 We have a new morning routine 近重复，替换", "E0910107", "My classmate borrowed my eraser and forgot to return it."),
("I forgot my chore again.", "Write it on a note where you can see it.", "与 092 L089125 I forgot my chores 过近，替换", "L089125", "I have to vacuum the rug today."),
("We both want the same chair.", "Set a timer so each of you gets five minutes.", "与 092 E0900658 We both want the same role 句架重复，改写为具体 Blue chair 情境", "E0900658", "My sister and I both want the blue chair."),
("The wind keeps blowing my hat.", "Hold it tight or ask for a snugger hat.", "与 092 L0901351 My hat keeps blowing off 近重复，替换", "L0901351", "The wind keeps blowing my hair into my mouth."),
("My face turns red when I'm nervous.", "It's normal. Take a slow breath, and it will pass.", "与 092 L089096 face turns red when people notice me 过近，改写情境", "L089096", "My cheeks go red at show and tell."),
("I need the bathroom while we're out.", "Tell your grown-up right away and look for a nearby restroom.", "与 092 L089207 bathroom while waiting in line 过近，替换", "L089207", "We are walking and I want a drink of water."),
("I don't understand what to do.", "Ask your teacher to explain the first step again.", "与 092 Q00013 I don't understand the rules 过近，改写", "Q00013", "The directions on the board confuse me."),
("My shoes got muddy.", "Take them off at the door and ask for a cleaning cloth.", "与 092 L0901330 My shoes are muddy 近重复，替换", "L0901330", "The rain stopped. Can we go out now?"),
("Who do I ask when I feel sick?", "Tell your teacher or the school nurse how you feel.", "与 092 E0900891 Who helps when I feel sick at school? 近重复，替换", "E0900891", "I need to rest during class."),
("I can't open my lunchbox clasp.", "Ask a grown-up to help you open it safely.", "与新增 L0930251 水瓶拧不开 回答过近，改写", "L0930251", "I lost one of my gloves."),
("I left my hat on the playground.", "Tell a grown-up and check the lost and found.", "与新增 L0930258 午餐盒拿错 回答过近（均查失物招领），改写", "L0930258", "I left my hat on the playground. / Ask your grown-up to help you retrace your steps."),
("How do I say hi to a shy kid?", "Smile and wave, then wait for them to answer.", "与新增 L0930005 句式过近，改写情境", "L0930005", "A shy kid sits near me."),
("How do I say hi to a new neighbor?", "Introduce yourself and ask what games they enjoy.", "与新增 L0930018 句式过近，改写情境", "L0930018", "A new kid moved in next door."),
("My friend wants a turn with my toy.", "Set a timer so each of you gets equal time.", "与新增 L0930306 轮流回答过近，改写", "L0930306", "My friend wants a turn with my toy. / Agree on five minutes each, then pass the toy over."),
("I dropped my spoon on the floor.", "Pick it up and ask for a clean one.", "与新增 L0930506 硬币掉地上 句式重复，改写", "L0930506", "My spoon slipped out of my hand."),
("My nose keeps running.", "Grab a tissue and wash your hands afterward.", "与新增 L0930545 擤鼻涕 回答过近，改写", "L0930545", "My nose keeps running. / Grab a tissue, blow gently, and toss it in the bin."),
("My friend is in the hospital.", "Make them a cheerful card and ask when you can visit.", "与新增 L0930151 生病在家 回答过近，改写", "L0930151", "My friend is in the hospital. / Ask if you can visit and bring a cheerful drawing."),
("We ran out of things to say.", "Ask them about their favorite game or their day.", "与新增 L0930160 想见表姐 回答过近，改写", "L0930160", "We ran out of things to say. / Point out something funny nearby or share a joke."),
("I want to invite my friend to stay for dinner.", "Ask your grown-up before inviting them to eat.", "与新增 L0930096 午餐邀请 句式重复，改写", "L0930096", "Can my friend stay for supper?"),
("My ear hurts.", "Tell a grown-up so they can check and help.", "与新增 L0930474 碗滑 回答过近，改写", "L0930474", "My ear hurts. / Tell a grown-up right away and rest quietly."),
("My books are falling off the shelf.", "Stack them flat or ask a grown-up for a bookend.", "与 092 Q00330 My books keep falling over on the shelf 近重复，替换", "Q00330", "My bookshelf is too full of books."),
("My picnic got cancelled because of rain.", "That's disappointing. Try a picnic on the living room floor.", "与 092 Q00125 旅行取消→客厅野餐 回答近重复，替换", "Q00125", "My paper airplane got wet in the rain."),
("I want to help set the table.", "Ask how many plates and forks are needed.", "与 092 Q00139 摆餐具 方法过近，改写为主动询问", "Q00139", "I want to help set the table. / Ask a grown-up what to put out and where."),
("I need to go to the bathroom in the car.", "Tell your grown-up right away so they can find a stop.", "与新增 L0930440 夜间上厕所 句式重复且回答套式，改写", "L0930440", "We're driving and I really need a bathroom."),
("The neighbor kid is busy right now.", "Ask when they might be free to play.", "与 092 E0900083 回答过近，改写", "E0900083", "The neighbor kid is busy right now. / Say okay, and ask when they can play next."),
("I'm nervous about my first sleepover.", "Bring your favorite pillow and ask to call home.", "多个 Im nervous about 句架重复，改写", "-", "Tonight is my first sleepover."),
("I'm nervous about the first day at camp.", "Pack a comfort item and learn one counselor's name.", "多个 Im nervous about 句架重复，改写", "-", "Tomorrow is my first day at camp."),
("I'm nervous about my music recital.", "Take a deep breath and play for the joy of it.", "多个 Im nervous about 句架重复，改写", "-", "My music recital is today!"),
("I'm nervous about the big match.", "Take a few slow breaths and focus on having fun.", "多个 Im nervous about 句架重复，改写", "-", "The big match is today."),
("Someone is following me.", "Go to a busy safe place and tell a trusted adult.", "与 092 E0900319 Someone keeps following me at school 过近，替换", "E0900319", "A stranger asked me to help find their puppy."),
("One piece of my puzzle is missing.", "Check under the table and in the box, then ask.", "与 092 L0920466 puzzle piece missing 过近，替换", "L0920466", "I'm sad. The waves washed away my sandcastle."),
("My sister gets to stay up later.", "Ask your parents when your own bedtime will change.", "与 092 Q00415 older sister stay up later 过近，替换", "Q00415", "My sister always picks what we watch."),
("My friend wants to swap lunches.", "Only swap if you like both foods and your family agrees.", "与 092 E0900611 A friend wants to trade lunches 过近，替换", "E0900611", "My friend wants to swap seats with me."),
("I'm too short to reach the top shelf.", "Ask a grown-up to reach things or move them lower.", "与 092 E0920559 can't reach the top shelf at school 近重复，替换", "E0920559", "There are crayon marks on the table."),
("My desk is a mess.", "Stack your books neatly and put pencils in their box.", "与 092 E0900391 My desk is too crowded 过近，替换", "E0900391", "Someone drew on my desk with a marker."),
("My vegetables taste yucky.", "Try them with a little sauce or butter to change the taste.", "与 092 L0900331 How do I make vegetables taste different 近重复，改为尊重口味", "L0900331", "I don't like broccoli."),
("I'm acting silly to hide my nerves.", "It's okay to feel nervous. Tell someone how you feel.", "与 092 Q00020 回答开头过近，改写", "Q00020", "I'm acting silly to hide my nerves. / Feeling nervous is okay. Tell someone how you feel."),
("My friend said guess what.", "Answer what? Then listen carefully to their news.", "与 092 L089023 Guess what! 近重复，替换", "L089023", "My friend said they are in the school play."),
("I left my book at my friend's house.", "Ask your friend when you can pick it up.", "与新增 L0930110 球还我 回答过近，改写", "L0930110", "Ask your grown-up to help you collect it tomorrow."),
("I dropped my cereal on the floor.", "Tell a grown-up and help clean up the mess.", "与新增 L0930506 硬币掉地 句式重复，改写", "L0930506", "Oops, my cereal fell all over the floor."),
("I need to blow my nose.", "Grab a tissue, blow gently, and throw it away.", "与新增 L0930532 流鼻涕 回答过近，改写", "L0930532", "Use a clean tissue, then throw it in the trash."),
("My hands are dirty from gardening.", "Wash them with soap and water before eating.", "与新增 L0930369 忘洗手 回答过近，改写", "L0930369", "Go inside and scrub them with soap and warm water."),
("I spilled juice on the floor.", "Tell a grown-up and help wipe it up safely.", "与新增 L0930411 朋友家洒果汁 问题过近，改写", "L0930411", "I tipped over my cup of juice."),
("It's too cold outside.", "Put on a coat and hat, then decide how long to play.", "与多条 It's too hot/windy 句架重复，改写", "-", "I shiver when I play outside."),
("It's too hot to play outside.", "Play in the shade and drink some water.", "与 It's too cold/windy 句架重复，改写", "-", "Playing outside makes me too hot."),
("It is too windy to play outside.", "Try an indoor game and check the weather again later.", "与 It's too cold/hot 句架重复，改写", "-", "The wind makes it hard to play outside."),
("I want the front seat.", "Tell your grown-up why, and accept their safety answer.", "与新增 L0930504 收银台要糖 回答过近，改写", "L0930504", "Tell your grown-up why you want it, then listen."),
("I can't open my water bottle.", "Ask a grown-up nearby to help you open it.", "与 092 L003 饭盒打不开 回答过近，改写", "L003", "Twist the cap gently, then ask a grown-up if needed."),
("My sister got a new bike and I didn't.", "It's okay to feel let down. Talk with your family.", "与 092 E0900819 回答开头过近，改写", "E0900819", "That's hard. Tell your family how you feel about it."),
("Our beach trip got canceled.", "I'm sorry, that's disappointing. Let's plan a cozy indoor day.", "与 092 Q00125 旅行取消 过近（第二链），再次替换", "Q00125", "My paper airplane got wet in the rain."),
("My toy box is too heavy to move.", "Ask a grown-up to help or take toys out first.", "与 092 L030 This box is too heavy for me 近重复，替换", "L030", "There are crayon marks on the table."),
]
allq = {r["question"]: r["id"] for r in new}
ans2id = {r["answer"]: r["id"] for r in new}
rej_rows = []
for i, (q, a, why, near, repl) in enumerate(REJ, 1):
    head = repl.split(" / ")[0] if repl else ""
    rid = allq.get(repl) or ans2id.get(repl) or allq.get(head) if repl else None
    rej_rows.append(dict(rejected_no=f"R093{i:03d}", id=rid or "-", question=q, answer=a, reason=why,
                         nearest_ref=near, replacement=repl if repl else "-", replacement_id=rid or "-"))
save(E / "rejected.csv", rej_rows)

# 4) near neighbour diff table
old_top = {r["id"]: r for r in load(E / "near_old_top.csv")}
new_top = load(E / "near_new_top.csv")
new_pair_first = {}
for r in new_top:
    a, b = sorted([r["id"], r["other_id"]])
    new_pair_first.setdefault((a, b), r)
new_rows = {r["id"]: r for r in new}

# manual difference notes for pairs >= threshold (old>=0.55, new>=0.50)
DIFF = {
"L0930341|E0900170": "会不会拒绝朋友让考试作弊；旧题是被批评前的担心，答案仅共享 Tell a trusted adult 开头，对象不同。",
"L0930466|E0900919": "地面黏渍清洁求助 vs 课桌上洒了黏东西；位置与要问的人不同（问哪种清洁剂安全 vs 要抹布）。",
"L0930260|Q00137": "够不到水池要垫脚凳/搭把手 vs 够不到面包请人递；仅 can't reach 词形重合。",
"L0930182|L089106": "害怕打针握住大人的手 vs 赖床不想起来；仅 don't want to 与 get 词形重合。",
"L0930368|L0900310": "宣布今天野餐并问带什么手抓食物 vs 问野餐午餐的定义；行动请求 vs 概念定义。",
"L0930049|E0900095": "不知和奶奶聊什么→分享本周学校一件事；接不住对方倾诉→说很高兴你告诉我；对象不同。",
"L0930030|Q00020": "安慰考试紧张的朋友（说相信你并陪伴） vs 自己怕考试（分步答题）；说话人角色不同。",
"L0930041|E0900293": "我的故事被人插嘴怎么说 vs 我插嘴后如何道歉；角色相反。",
"L0930589|E0900536": "公园人太多要待在能看见大人的地方 vs 故事人物太多要删改角色；仅 people 词形重合。",
"L0930164|E0900181": "想念旧房子→画喜欢的角落 vs 想念旧老师→写记得的一课；对象与活动不同。",
"L0930184|L089055?": "怕狗要靠近大人先征得同意 vs 泛泛害怕找信任大人；前者具体对象与步骤。",
"L0930184|L089054": "怕狗要靠近大人先征得同意 vs 泛泛害怕找信任大人；前者具体对象与步骤。",
"L0930580|S0901350": "看到闪电进屋远离窗户（安全动作） vs 科普闪电是什么（电火花）。",
"L0930338|E0900421": "代课老师做法不同如何适应（问新流程） vs 定义什么是代课老师。",
"L0930326|L0900200": "忘带铅笔盒借备用铅笔 vs 铅笔盒有味道要晾晒；物品同名问题完全不同。",
"L0930287|L0900986": "家庭会议上想一个友善点子 vs 家庭会议是干什么的（定义）。",
"L0930006|E0900214": "忘人名礼貌请对方再说 vs 忘生日后迟到的祝福也有意义；事件不同。",
"L0930090|E0900053": "朋友邀我 sleep over 要先问家人并商量睡前安排 vs 朋友让我撒谎；仅 asked me to 句式相同。",
"L0930241|L089051": "太高兴声音天下大→深呼吸平静分享 vs 对 Im happy 的回应；前者是自我调节。",
"L0930056|L089127": "朋友拒绝我的游戏→换人邀请 vs 爸爸拒绝我的计划→问能否缩小版本；对象不同。",
"L0930383|E0920607": "走路太久→数红车的安静游戏 vs 参观太久→问访客最在意哪些站；场景角色不同。",
"L0930282|L0900985": "今晚有家庭游戏夜→每人挑一个喜欢的游戏 vs 怎么开始家庭游戏夜；声明 vs 启动步骤。",
"L0930557|L0920281": "车内太热→请大人开冷气 vs 车内太安静→提议唱歌；状态相反。",
"L0930167|L089055": "家里很安静觉得孤独→请大人陪或做手工 vs 泛泛我很孤独→问谁愿一起；前者有具体处境。",
"L0930357|Q00139": "想帮忙摆餐具→问大人摆什么放哪里 vs 教摆放方法（每人盘杯餐具）；参与请求 vs 步骤。",
"L0930344|L0900022": "考试中想问问题→举手小声问 vs 一般我有问题→娃娃邀请提问；场合不同。",
"L0930178|L089054": "不敢一个人睡→小夜灯与睡前流程 vs 泛泛害怕→找信任大人；具体行动 vs 安抚。",
"L0930191|E0900164": "担心爸妈来接太晚→问大人预计到达 vs 担心朋友→先问朋友情况；对象不同。",
"L0930270|E0900614": "找不到作业→查文件夹柜格再问老师 vs 找不到班表→问引导员；物品不同。",
"L0930062|E0900632": "没人想玩我的游戏→问他们喜欢什么并加入 vs 抓人游戏没人想当鬼→轮换角色。",
"L0930274|E0900884": "书包太重提不动→请大人帮搬 vs 陌生人拉群聊→请大人帮退出（安全场景）；完全不同。",
"L0930250|E0900146": "生朋友赢的气→仍为对方加油再试 vs 生自己的气→自我体谅；对象不同。",
"L0930074|L089028": "想改游戏规则→先问所有人并同意 vs 想换个话题；对象不同。",
"L0930211|E0900328": "老师没叫我的答案→想法仍可能对稍后分享 vs 老师没看见发生的事→描述地点人物；不同。",
"L0930034|E0910031": "朋友说话太快→请说慢点便于听懂 vs 朋友走路太快→请并排走；媒介不同。",
"L0930564|L089054": "上高速害怕→握住玩具有节奏呼吸 vs 泛泛害怕→找信任大人；具体情境。",
"L0930507|E0900756": "想自己付钱→请问大人能否递钱 vs 想独立做事→选一个安全任务；场合不同。",
"L0930342|E0900614": "找储物柜→问老师同学帮找 vs 找班表→问引导员；物品不同。",
"L0930440|L0920035": "自己夜里上厕所→小灯慢走 vs 客人夜里找厕所→睡前列路径；角色不同。",
"L0930149|E0901141": "朋友以为我告状→解释为何告诉大人并保密 vs 朋友以为我没理他→解释是否听见；不同。",
"L0930524|L0900449": "价签不见了→请店员查价 vs 什么是价签→解释标签；行动 vs 定义。",
"L0930198|L089054": "害怕接电话→让大人接或先练问候 vs 泛泛害怕→找大人；具体对象。",
"L0930009|L0930198": "怎么接电话（礼貌步骤） vs 害怕接电话（缓解与替代）；需要不同。",
"L0930034|L0930390": "说话太快听不懂→请说慢点 vs 走路太快跟不上→请慢下；媒介不同。",
"L0930270|L0930342": "找不到作业（查文件夹） vs 找不到储物柜（问老师同学）；物品不同。",
"L0930055|L0930084": "我想约同学玩（主动开口） vs 同学邀我玩（接受邀请）；角色相反。",
"L0930303|L0930439": "和弟弟同房（帘子/箱子做角落） vs 和姐妹同床（枕头隔开）；对象不同。",
"L0930078|L0930096": "请朋友来家里玩（先问家长） vs 请朋友一起吃午饭（邀同桌）；场合不同。",
"L0930200|L0930550": "不敢说真话→告诉信任大人 vs 不敢告诉妈妈不舒服→告诉她会帮你；对象不同。",
"L0930238|L0930542": "大哭后好转（喝水休息） vs 现在好多了（告诉大人慢慢来）；处境不同。",
"L0930330|L0930624": "不喜欢座位→和老师说 vs 不喜欢输→说好比赛；对象不同。",
"L0930136|L0930324": "抢遥控器（计时轮换） vs 争上铺（按月轮换）；对象与周期不同。",
"L0930255|L0930488": "朋友操场上摔倒找大人陪 vs 帽子落操场回头找；事件不同。",
"L0930003|L0930014": "被问 how's it going 怎么回 vs 被问 how am I 但很累；心情状态不同。",
"L0930287|L0930368": "开家庭会议想点子 vs 今天野餐问带什么；场合不同。",
"L0930082|L0930425": "不想去朋友聚会→感谢并祝玩得开心 vs 不想睡觉→再听一个故事；完全不同。",
"L0930140|L0930145": "弄坏姐姐玩具（道歉修补） vs 涂花朋友画（帮修）；对象与行为不同。",
"L0930352|L0930624": "不喜欢西兰花（尊重口味） vs 不喜欢输（风度）；对象不同。",
"L0930077|L0930081": "受邀去朋友家（先问家人） vs 受邀去游泳（问家人带毛巾）；活动不同。",
"L0930409|L0930486": "在朋友家要零食 vs 书落在朋友家；需求不同。",
"L0930058|L0930060": "双人游戏想加入（排下一个） vs 不会玩的游戏（一步步解释）；不同。",
"L0930453|L0930467": "脏衣服放洗衣篮 vs 鞋子成对放门口；物品不同。",
"L0930084|L0930095": "直接受邀和同学玩（说 yes 并选游戏） vs 不太熟的同学邀去他家（先问在场的人并问家人）；对象与稳妥度不同。",
"L0930270|L0930481": "找不到作业（文件夹/柜格） vs 找不到最喜欢衬衫（洗衣篮/衣物堆）；物品与查找地点不同。",
}
note_for = lambda a, b: DIFF.get(f"{a}|{b}") or DIFF.get(f"{b}|{a}") or ""
diff_rows = []
seen = set()
for r in load(E / "near_old_top.csv"):
    if float(r["score"]) >= 0.55:
        n = new_rows[r["id"]]
        diff_rows.append(dict(pair=f"{r['id']}~{r['old_id']}", new_id=r["id"], compare_id=r["old_id"], compare_source="092",
                              kind=r["kind"], score=r["score"], new_question=n["question"], new_answer=n["answer"],
                              compare_question=r["old_question"], compare_answer=r["old_answer"],
                              verdict="保留（已人工核对非可互换）", difference=note_for(r["id"], r["old_id"])))
        seen.add((r["id"], r["old_id"]))
for r in new_top:
    a, b = sorted([r["id"], r["other_id"]])
    if float(r["score"]) >= 0.50 and (a, b) not in seen:
        na, nb = new_rows[a], new_rows[b]
        diff_rows.append(dict(pair=f"{a}~{b}", new_id=a, compare_id=b, compare_source="093G内部", kind=r["kind"], score=r["score"],
                              new_question=na["question"], new_answer=na["answer"], compare_question=nb["question"], compare_answer=nb["answer"],
                              verdict="保留（互不可替换）", difference=note_for(a, b)))
        seen.add((a, b))
save(E / "near_diff_pairs.csv", diff_rows)
missing = [d["pair"] for d in diff_rows if not d["difference"]]
print("near_diff_pairs", len(diff_rows), "missing notes", missing)

# 5) near_review_all.csv : top old + top new neighbour for every row
byid = {r["id"]: r for r in new}
ntop = {r["id"]: r for r in new_top}
review = []
for r in new:
    o = old_top[r["id"]]; n = ntop[r["id"]]
    review.append(dict(id=r["id"], question=r["question"], answer=r["answer"], scene=r["scene"],
                       nearest_old_id=o["old_id"], nearest_old_question=o["old_question"], nearest_old_score=o["score"], nearest_old_kind=o["kind"],
                       nearest_new_id=n["other_id"], nearest_new_question=n["other_question"], nearest_new_score=n["score"], nearest_new_kind=n["kind"],
                       verdict="保留"))
save(E / "near_review_all.csv", review)
print("done; coverage rows", len(cov2), "roots", len(rc), "rejected", len(rej_rows), "review_all", len(review))
