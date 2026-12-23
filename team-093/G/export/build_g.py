# -*- coding: utf-8 -*-
"""Build G deliverables from per-batch drafts.

Run:  python -B 093/G/export/build_g.py
Reads 093/G/work/drafts/batchNN.txt (need|question|answer|root), coverage.csv (plan)
Writes export/batches/batchNN.csv and export/input.csv (id,question,answer,intent,domain,scene,root,keyword).
"""
import csv, re, sys, io, json, collections
from pathlib import Path

G = Path(__file__).resolve().parents[1]
D0 = G.parents[1]
DRAFTS = G / "work" / "drafts"
EXPORT = G / "export"

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

WORD_RE = re.compile(r"[A-Za-z0-9]+(?:'[A-Za-z]+)?")
def words(s): return WORD_RE.findall(s)
def norm_tokens(s): return re.findall(r"[a-z0-9]+", s.lower())

STOP = set("""a an the i me my mine you your yours we us our ours he him his she her hers it its they them their theirs
am is are was were be been being do does did have has had can could will would shall should may might must
to of in on at for with by from up down out off over under again then than as so and but or if when what where who whom whose which why how
this that these those there here not no yes too very just also into about after before all some any each every one two
i'm i've i'll i'd you're you've you'll you'd don't can't won't didn't doesn't isn't aren't wasn't weren't haven't hasn't hadn't wouldn't shouldn't couldn't let's it's that's what's he's she's they're we're there's who's how's i'll you'll we'll they'll""".split())

def load_coverage():
    with (EXPORT / "coverage.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def main():
    cov = load_coverage()
    plan = {}  # batch -> [(scene, planned)]
    for r in cov:
        plan.setdefault(r["batch"], []).append((r["scene"], int(r["planned_count"])))
    # corpus frequency for keyword choice
    freq = collections.Counter()
    with (D0 / "092" / "content" / "combined.csv").open(encoding="utf-8-sig", newline="") as f:
        old_rows = list(csv.DictReader(f))
    for r in old_rows:
        freq.update(norm_tokens(r["question"]))

    batches = sorted(DRAFTS.glob("batch*.txt"))
    all_rows = []
    problems = []
    seq = 0
    for bf in batches:
        bno = re.search(r"(\d+)", bf.name).group(1)
        scenes = plan.get(bno, [])
        lines = [ln.strip() for ln in bf.read_text(encoding="utf-8").splitlines() if ln.strip()]
        expected = sum(p for _, p in scenes)
        if len(lines) != expected:
            problems.append(f"batch{bno}: {len(lines)} lines != planned {expected}")
        counts = []
        for scene, pn in scenes: counts.append(pn)
        idx = 0
        b_rows = []
        for ln in lines:
            parts = ln.split("|")
            if len(parts) != 4:
                problems.append(f"batch{bno}: bad fields: {ln[:60]}")
                continue
            need, q, a, root = [x.strip() for x in parts]
            # scene by cumulative counts
            k = 0; acc = 0
            while k < len(counts) and idx >= acc + counts[k]:
                acc += counts[k]; k += 1
            scene = scenes[k][0] if k < len(scenes) else "?"
            idx += 1
            seq += 1
            rid = f"L093{seq:04d}"
            qw, aw = len(words(q)), len(words(a))
            if not (2 <= qw <= 11):
                problems.append(f"{rid}: Q {qw} words: {q}")
            if not (5 <= aw <= 14):
                problems.append(f"{rid}: A {aw} words: {a}")
            wtoks = [w.lower() for w in WORD_RE.findall(q)]
            plain = [t for i, t in enumerate(wtoks)
                     if "'" not in t and not (i + 1 < len(wtoks) and wtoks[i + 1].startswith("'"))
                     and not (i > 0 and wtoks[i - 1].endswith("'"))]
            cands = [t for t in plain if t not in STOP]
            pool = cands if cands else plain or wtoks
            keyword = min(pool, key=lambda t: (freq.get(t, 0), wtoks.index(t)))
            if keyword not in norm_tokens(q):
                problems.append(f"{rid}: keyword not in question: {keyword}")
            root = pick_root(scene, need + " " + q)
            b_rows.append(dict(id=rid, question=q, answer=a, intent=f"{scene} / {need}", domain="生活与情绪", scene=scene, root=root, keyword=keyword))
        (EXPORT / "batches").mkdir(exist_ok=True)
        with (EXPORT / "batches" / f"batch{bno}.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader(); w.writerows(b_rows)
        all_rows.extend(b_rows)

    with (EXPORT / "input.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader(); w.writerows(all_rows)

    # uniqueness checks
    def norm(s): return " ".join(re.findall(r"[a-z0-9]+", s.lower().replace("'", "").replace(chr(8217), "")))
    for col in ("id", "question", "answer", "intent"):
        seen = {}
        for r in all_rows:
            key = norm(r[col]) if col != "intent" else r[col].strip()
            if key in seen:
                problems.append(f"dup {col}: {r['id']} {seen[key]}")
            seen[key] = r["id"]
    print("rows", len(all_rows), "batches", len(batches))
    print("Q words", collections.Counter(len(words(r["question"])) for r in all_rows))
    print("A words", collections.Counter(len(words(r["answer"])) for r in all_rows))
    print("scenes", len({r["scene"] for r in all_rows}), collections.Counter(r["scene"] for r in all_rows))
    print("roots", len({r["root"] for r in all_rows}))
    print("root counts:", collections.Counter(r["root"] for r in all_rows).most_common())
    print("problems:", len(problems))
    for p in problems[:120]:
        print("  ", p)
    return problems

FIELDS = ["id", "question", "answer", "intent", "domain", "scene", "root", "keyword"]

# Common base root words (reused from the 092 life root vocabulary) assigned per scene by need triggers.
ROOT_RULES = {
  "打招呼与回应": [("name", r"\bname\b|call\b|introduc"), ("thanks", r"thank|compliment|nice day|good luck|nice to see|tall"), ("talk", r"phone|asked|what's up|how's it going|how i am|tired"), ("meet", r"meet|neighbor|new kid|park|aunt|grandma|teacher|coach|mom|dad|kid|forgot|ignored")],
  "接话与闲聊": [("say", r"joke|news|guess|never|don't know|problem|tell me|said|say|story|interrupt"), ("ask", r"question|asked|favorite|games|pet|want to be|grandma|new kid|what|how do i"), ("listen", r"hear|fast|listen|understand|interrupt|stopped|quiet|talk"), ("talk", r"")],
  "想一起玩": [("turn", r"turn|round|line|after|wait|slide|separate|two|can't keep|too shy"), ("game", r"game|rules|cards|soccer|rope|lead|tower|cards|know"), ("friend", r"friend|classmate|neighbor|brother|kids|group|nobody|someone"), ("play", r"")],
  "邀请与婉拒": [("no", r"don't want|can't|tired|busy|said no|no\b|barely|snack"), ("play", r"play|draw|recess|game|swim|club|lunch"), ("friend", r"friend|classmate|new kid|grandparents|two|house"), ("plan", r"plan|Saturday|promise|sleep|changed|ask|come"), ("invite", r"")],
  "分享与轮流": [("turn", r"turn|swing|bike|first|steer|order|wait|line|next"), ("borrow", r"borrow|lent|lend|book|return|back|delay|jacket"), ("fair", r"fair|biggest|equal|half|split|piece|cookie|snack|share"), ("share", r"share|toy|sticker|trade|swap|scissors|apple|window|desk|cousin|brother"), ("wait", r"wait|queue|line|timer")],
  "冲突与修复": [("feel", r"feel|hurt|sad|mean|still|odd|words|cried|cries|crying|miss|shy|odd|again"), ("mad", r"mad|angry|temper|fight|pushed|teasing|laughing|yelled|blamed|trouble|remote|cheated|started|baby|told"), ("repair", r"fix|broke|broken|project|doodle|card|toy|picture|mess|accident|mistake"), ("friend", r"friend|sister|brother|friends|team"), ("sorry", r"")],
  "孤单与想念": [("friend", r"friend|friends|cousin|classmate|kid|best|walked|left|picked|hug"), ("miss", r"miss|moved|far|away|camp|trip|old|working|late|hospital|sick|home|quiet|class"), ("lonely", r"alone|lonely|nobody|no one|left|quiet|only|recess|lunch|talk"), ("play", r"play|game|hug|craft|activity|color|draw")],
  "紧张与害怕": [("worry", r"worry|worried|forget|lines|mess up|nobody|late|fail|forget|test|tryouts|recital|perform|speech"), ("brave", r"raise|hand|try|practice|speak|recital|tryouts|perform|answer|shy|new kids"), ("calm", r"sleep|night|alone|monsters|bath|dark|thunder|hallway|bed|home"), ("feel", r"feel|tummy|shake|red|heart|sick|scared|afraid|nervous|dentist|shot|dogs|truth|camp|sleepover"), ("fear", r"scared|afraid|fear|nervous")],
  "失望与落空": [("hope", r"hope|hoped|waited|maybe|came|saved|part|contest|leader|picked|invited|party|picnic|plan|wanted|practiced|grades|bike|contest|drawing|prize"), ("lost", r"lost|broke|ruined|dropped|cancelled|died|wet|burned|popped|fell|cup|balloon|tower|mud|ugly"), ("feel", r"feel|sad|upset|hurt|heart|let down|disappointing|disappointed|nobody|idea|leaving"), ("sad", r"")],
  "情绪平复": [("mad", r"mad|angry|fight|hit|slam|shout|ruins|annoy|grumpy|told|door|winning|jealous"), ("calm", r"calm|breathe|quiet|slow|count|still|stretch|settle|rest|tired|rub|breath|stressed|homework"), ("sad", r"cry|crying|sad|disappointed|upset|alone|why|mood|embarrassed|hide|silly|nervous|scared"), ("feel", r"")],
  "求助与安全": [("safe", r"safe|stranger|following|worried|worrying|locked|noise|window|glass|dizzy|fall|fell"), ("ask", r"ask|teacher|question|explain|understand|busy|hand|sick|nurse|help|need"), ("tell", r"tell|spoke|pushed|took|spilled|hurt|sick|nurse|dizzy|worrying|happened|bigger|homework"), ("find", r"find|lost|missing|seat|row|classroom|homework|bottle|zipper|reach|handle|lift"), ("help", r"")],
  "家庭日常": [("home", r"home|house|bed|room|dinner|breakfast|table|screen|clothes|cook|music|game night"), ("talk", r"talk|tell|share|story|stories|listen|jokes|laughs|speak|calm|meeting|screen"), ("help", r"help|cook|chore|table|dinner|breakfast|together|clothes|pet|work|planning"), ("care", r"tired|sick|bed|arguing|feel|hug|busy|missing|grandma|aunt"), ("family", r"")],
  "兄弟姐妹日常": [("share", r"share|took|snack|game|shoes|chair|room|bunk|draw|toy|mess|hug|crying"), ("fair", r"fair|turn|tells|stronger|hates|model|music|twin|walk|new|later|around|little"), ("play", r"play|movies|baby|hugs|draw|game"), ("family", r"")],
  "上学与课堂": [("teacher", r"teacher|tapping|noisy|seat|seating|early|test|worksheet|routine|signed|substitute|members|helper"), ("class", r"class|group|members|present|cheat|seat|seating|routine|time|chat"), ("learn", r"learn|read|slower|easy|worksheet|time|homework|word|book|glue"), ("ask", r"ask|question|hand|hear|cold|help|case|forgot"), ("work", r"work|finished|glue|bell|locker|messy|lunch|clean"), ("school", r"")],
  "用餐时光": [("food", r"food|yucky|vegetables|allergic|salty|hot|cold|dessert|snack|picnic|bread|soup|plates|fork|spoon|eat|bite"), ("help", r"help|plates|table|clear|wash|cut|picnic|fork|soup|spoon"), ("meal", r"meal|dinner|lunch|breakfast|supper|dessert|snack"), ("table", r"table|seat|sit|elbow|sister|alone|chair|low"), ("eat", r"")],
  "出门与路上": [("walk", r"walk|feet|slow|cane|sidewalk|path|light|dog|far|tired|fast|feet|glove"), ("trip", r"trip|library|store|park|sun|bathroom|home|bus|elevator|intersection|button|cross|shoes|jacket|forgot|bring"), ("wait", r"wait|stop|late|missed|forgot|crosswalk|light"), ("go", r"")],
  "做客与待客": [("visit", r"visit|house|staying|sleep|grandmother|grandma|aunt|mom|parent|first|cousin"), ("play", r"play|game|inside|toys|draw|share|include|bored|toy"), ("home", r"home|house|door|leave|goodbye|morning|pack|clean"), ("thanks", r"thank|gift|snack|dinner|welcome|guest|shy"), ("guest", r"")],
  "睡前与早晨": [("bed", r"bed|blanket|pillow|dream|bedtime|sleep|sleepy|pajamas|goodnight|dark|shadow|light|lamp|night"), ("morning", r"morning|wake|alarm|slept|sun|dark|breakfast|rushed|clothes|coat|bus|cup|cereal"), ("tired", r"tired|feet|cold|longer|stop|sleepy|sleep"), ("time", r"time|minutes|timer|early|later|ready|wake"), ("sleep", r"")],
  "家务与收拾": [("help", r"help|chore|brother|sister|dad|mom|fold|water|garage|dishes|drawer|plate|trash"), ("home", r"home|room|floor|couch|door|trash|drawer|window|bed|blanket|picture"), ("find", r"find|put|where|missing|shelf|label|drawer|box|tidying|drawing|socks|shoes"), ("room", r"room|toy|books|blanket|clothes|mess|books"), ("clean", r"")],
  "穿衣与物品": [("clothes", r"clothes|shirt|coat|pants|sweater|outfit|pajamas|tag|boots|shoes|socks|wrong foot|clasp|hair"), ("lost", r"lost|find|missing|left|forgot|pocket|hole|wrong"), ("wash", r"dirty|wash|soak|smell|wet|milk|paint|itchy|tag"), ("find", r"find|lost|search|check|pocket|missing"), ("wear", r"")],
  "买东西与等候": [("money", r"money|coin|coins|save|pay|costs|price|budget|enough|list|gift|save"), ("wait", r"wait|line|queue|bored|closing|shopping|bank|checkout|long|next"), ("store", r"store|shop|cashier|shelf|candy|window|list|gift|worker|toy|buying"), ("plan", r"decide|choose|gift|wish list|open|list|save|budget|want"), ("buy", r"")],
  "身体不舒服": [("care", r"tell|grown-up|mom|teacher|rest|water|help|wait|better|slow|bandage|medicine"), ("hurt", r"hurt|pain|sore|cut|bleed|blister|splinter|cough|sick|tummy|head|throat|tooth|ear|gums|legs|eyes|weak|hot|cold|bump|medicine|coughing|nose|tongue|ear"), ("help", r"help|tell|medicine|bandage|call|afraid"), ("feel", r"feel|better|weak|tired|sleepy|hot|cold|sick"), ("hurt", r"")],
  "乘车途中": [("wait", r"wait|train|stuck|traffic|there|minutes|boring|early|platform"), ("go", r"go|car|bus|trip|ride|highway|seat|seatbelt|buckle|window|side|under|door"), ("play", r"play|game|music|sing|snack|activity|toy|joke|boring|truck|saw"), ("baby", r"baby|sister|brother|crowded|kicking|ears|sleep|seat"), ("trip", r"")],
  "户外与变天": [("park", r"park|playground|slide|swing|ball|bushes|people|sprinkler|climb|tree|kite|slide|gate"), ("trip", r"trip|garden|puddle|rain|wind|snow|cold|hot|dark|gray|lightning|outside|inside|sun|bee|wet|muddy|windy"), ("walk", r"walk|boots|muddy|gloves|paper|hat|climb|tired|early|inside"), ("play", r"")],
  "运动与输赢": [("game", r"game|match|goal|team|teams|shot|race|checkers|won|win|tied|losing|loser|teammate|coach|play|basketball"), ("try", r"try|practice|better|faster|quit|cast|diving|sports|missed|silly"), ("team", r"team|coach|teammate|blaming|yelled|bragged|goal|bench|cast"), ("play", r"play|game|won|tied|winner|race|lost|shot"), ("sport", r"")],
  "初到新环境": [("school", r"school|class|classroom|teacher|rules|group|lunch|bus|program|club|team|camp|dance|art|classmate|new kid"), ("meet", r"meet|name|introduce|someone|classmate|neighbor|alone|know|group|hi"), ("home", r"house|room|moved|boxes|town|neighbor|home|new"), ("friend", r"friend|classmate|someone|kid|group|neighbor|everyone|alone"), ("change", r"")],
}

def pick_root(scene, text):
    t = text.lower()
    for root, rx in ROOT_RULES.get(scene, []):
        if rx and re.search(rx, t):
            return root
    return ROOT_RULES.get(scene, [("talk", "")])[0][0]
if __name__ == "__main__":
    probs = main()
    sys.exit(1 if any(p.startswith(("batch", "dup")) for p in probs) else 0)
