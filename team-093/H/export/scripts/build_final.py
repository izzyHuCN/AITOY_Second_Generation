# -*- coding: utf-8 -*-
"""Build 093/H export tables from drafts, near-neighbor sim, and source mapping.
Usage: python build_final.py
Reads read-only 092 baseline under D0; writes only under 093/H.
"""
import csv, json, re, sys, io, importlib.util, statistics, hashlib
from pathlib import Path
from collections import Counter, defaultdict
from urllib.parse import urlparse

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
P = Path(__file__).resolve()
H = P.parents[2] if P.parent.name == "scripts" else P.parents[1]
WORK = H / "work"
HERE = P.parent
DATA = HERE / "data" if HERE.name == "scripts" else WORK
EXPORT = H / "export"
EXPORT.mkdir(parents=True, exist_ok=True)
D0 = H.parents[1]

def load_drafts():
    p = WORK / "draft_all.json"
    if not p.exists():
        p = DATA / "draft_all.json"
    return json.loads(p.read_text("utf-8"))

def load_mod(name):
    for d in (HERE, WORK):
        f = d / (name + ".py")
        if f.exists():
            spec = importlib.util.spec_from_file_location(name, f)
            m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
            return m
    raise FileNotFoundError(name)

mapping = load_mod("mapping")
try:
    differences = load_mod("differences")
    DIFFS = differences.DIFFS
except Exception as e:
    print("WARN differences", e); DIFFS = {}

rows = load_drafts()
assert len(rows) == 600, len(rows)
sim = json.loads((WORK / "sim" / "batch_12.json").read_text("utf-8"))
pairs = {p["id"]: p for p in sim["pairs"]}
assert len(pairs) == 600

CJK = re.compile(r"[\u4e00-\u9fff]")
def tokens(t):
    return re.findall(r"[a-z0-9]+", t.lower().replace("'", "").replace("\u2019", ""))
def norm_url(u):
    u = (u or "").strip()
    if not u.startswith("http"): return ""
    p = urlparse(u)
    h = p.netloc.lower()
    if "@" in h or "@" in u or " " in u: return ""
    h = h.replace("www.", "")
    return h + p.path.rstrip("/").lower()
def host_of(u):
    return urlparse(u).netloc.lower().replace("www.", "")
def publisher(u):
    h = host_of(u)
    table = [
        ("kids.britannica.com", "Britannica Kids", "百科/儿童教育"),
        ("britannica.com", "Encyclopaedia Britannica", "百科"),
        ("oceanservice.noaa.gov", "NOAA", "政府/科研机构"),
        ("noaa.gov", "NOAA", "政府/科研机构"),
        ("usgs.gov", "U.S. Geological Survey", "政府/科研机构"),
        ("usda.gov", "USDA", "政府/科研机构"),
        ("physicsclassroom.com", "The Physics Classroom", "教学网站"),
        ("khanacademy.org", "Khan Academy", "教学网站"),
        ("nps.gov", "U.S. National Park Service", "政府/科研机构"),
        ("energy.gov", "U.S. Department of Energy", "政府/科研机构"),
        ("nist.gov", "NIST", "政府/科研机构"),
        ("usbr.gov", "U.S. Bureau of Reclamation", "政府/科研机构"),
        ("fda.gov", "FDA", "政府/科研机构"),
        ("cdc.gov", "CDC", "政府/科研机构"),
        ("nasa.gov", "NASA", "政府/科研机构"),
        ("epa.gov", "EPA", "政府/科研机构"),
    ]
    for suf, name, typ in table:
        if h.endswith(suf): return name, typ
    return h, "其他"
def ws(t):
    return re.sub(r"\s+", " ", (t or "")).strip()

# ---------- evidence index from saved search pools ----------
idx = {}
queries = set(); blocks = 0; site_queries = set()
def add_res(x, q):
    if not isinstance(x, dict): return
    link = x.get("link") or ""
    if not link.startswith("http") or "@" in link or " " in link: return
    n = norm_url(link)
    if not n: return
    title = ws(x.get("title")); snippet = ws(x.get("snippet")); content = ws(x.get("content"))
    if not (title or snippet or content): return
    cur = idx.get(n)
    score = len(snippet) + len(content[:600])
    if cur is None or score > cur["_score"]:
        idx[n] = dict(link=link, title=title, snippet=snippet, content=content, q=q or "", _score=score)
def add_block(blk, fname):
    global blocks
    if not isinstance(blk, dict): return
    q = blk.get("q") or ""
    res_list = None
    if isinstance(blk.get("res"), list):
        res_list = blk["res"]
    elif "link" in blk:
        res_list = [blk]
    if res_list is None: return
    blocks += 1
    if q:
        queries.add(q)
        if q.lower().startswith("site:"): site_queries.add(q)
    for x in res_list:
        add_res(x, q)
src_files = sorted((WORK / "sources").glob("*.json"))
for f in src_files:
    d = json.loads(f.read_text("utf-8"))
    if isinstance(d, list):
        for b in d: add_block(b, f.name)
    elif isinstance(d, dict):
        for k, v in d.items():
            if isinstance(v, list):
                for b in v: add_block(b, f.name)
            elif isinstance(v, dict) and ("res" in v or "link" in v):
                add_block(v, f.name)
if not idx:
    fb_path = DATA / "source_evidence_index.json"
    if fb_path.exists():
        ev_fb = json.loads(fb_path.read_text("utf-8"))
        for k, v in ev_fb.items():
            idx[k] = dict(link=v.get("link", ""), title=v.get("title", ""), snippet=v.get("snippet", ""), content=v.get("content", ""), q=v.get("q", ""), _score=1)
        print("fallback evidence index", len(idx))
print("evidence index urls", len(idx), "blocks", blocks, "distinct queries", len(queries), "site queries", len(site_queries))

# ---------- export/input.csv ----------
f_in = EXPORT / "input.csv"
with f_in.open("w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["id", "question", "answer", "intent", "domain", "scene", "root", "keyword"])
    for r in rows:
        w.writerow([r[k] for k in ("id", "question", "answer", "intent", "domain", "scene", "root", "keyword")])

# ---------- export/sources.csv ----------
source_rows = []
src_stats = Counter()
used_urls = set(); used_keys = set()
for r in rows:
    key, how = mapping.pick(r["scene"], r["question"])
    title, url = mapping.URLS[key]
    used_keys.add(key); used_urls.add(url)
    n = norm_url(url)
    ev = idx.get(n)
    level = "B" if ev else "C"
    support = r["support"] if CJK.search(r.get("support", "")) else r["intent"]
    support_src = "草稿支撑要点" if CJK.search(r.get("support", "")) else "intent（草稿 support 为占位符）"
    excerpt = ""
    if ev:
        excerpt = ev["snippet"] or ev["content"]
        excerpt = excerpt[:280]
    pub, stype = publisher(url)
    source_rows.append(dict(
        id=r["id"], scene=r["scene"], question=r["question"], url=url, title=title,
        publisher=pub, publisher_type=stype, source_key=key, source_match=how,
        verification_level=level,
        verification_method=("公开网页检索命中标题/摘要级，未逐页全文核验" if level == "B" else "主题背景页，未在已存检索结果中命中，待人工复核"),
        support_point=support, support_basis=support_src,
        evidence_excerpt=excerpt,
    ))
    src_stats[level] += 1
cols = ["id", "scene", "question", "url", "title", "publisher", "publisher_type", "source_key", "source_match",
        "verification_level", "verification_method", "support_point", "support_basis", "evidence_excerpt"]
with (EXPORT / "sources.csv").open("w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    for x in source_rows: w.writerow(x)
unique_B = {r["url"] for r in source_rows if r["verification_level"] == "B"}
unique_C = {r["url"] for r in source_rows if r["verification_level"] == "C"}

# ---------- export/near_neighbors.csv ----------
hi_thr = 0.70
near_rows = []
for r in rows:
    p = pairs[r["id"]]
    s = p["max_score"]
    if s >= 0.72: band = "高>=0.72"
    elif s >= 0.70: band = "关注0.70-0.72"
    elif s >= 0.64: band = "中0.64-0.70"
    else: band = "低<0.64"
    if s >= hi_thr:
        note = DIFFS.get(r["id"], "【缺少差异说明】")
        decision = "保留（差异已逐条说明）"
    elif s >= 0.64:
        note = "低于0.70关注线（中相似带），自动保留；未逐条人工撰写差异"
        decision = "保留"
    else:
        note = "低于0.64低相似带，自动保留"
        decision = "保留"
    near_rows.append(dict(id=r["id"], scene=r["scene"], question=r["question"], answer=r["answer"],
        max_score=f"{s:.4f}", band=band, near_id=p["near_id"], near_q=p["near_q"], near_a=p["near_a"],
        q_sim=f"{p['q_sim']:.4f}", a_sim=f"{p['a_sim']:.4f}", j_sim=f"{p['j_sim']:.4f}",
        decision=decision, difference_note=note))
ncols = ["id", "scene", "question", "answer", "max_score", "band", "near_id", "near_q", "near_a",
         "q_sim", "a_sim", "j_sim", "decision", "difference_note"]
with (EXPORT / "near_neighbors.csv").open("w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=ncols, lineterminator="\n"); w.writeheader()
    for x in near_rows: w.writerow(x)

# ---------- thresholds / scene stats ----------
scores = sorted([p["max_score"] for p in pairs.values()], reverse=True)
thresholds = {f">={th:.2f}": sum(1 for s in scores if s >= th) for th in (0.72, 0.70, 0.68, 0.64, 0.60, 0.55)}
scene_rows = defaultdict(list)
for r in rows:
    scene_rows[r["scene"]].append(r)

# ---------- export/coverage.csv ----------
cov = []
def add_cov(section, item, count, share="", note=""):
    cov.append(dict(section=section, item=item, count=count, share=share, note=note))
def share_of(n, d):
    return f"{n/d:.4f}" if d else ""

scenes_sorted = sorted(scene_rows, key=lambda s: (-len(scene_rows[s]), s))
# 1. scene distribution + unique phenomena
for sc in scenes_sorted:
    rs = scene_rows[sc]
    rids = {x["id"] for x in rs}
    urls = {mapping.URLS[mapping.pick(x["scene"], x["question"])[0]][1] for x in rs}
    keys = {mapping.pick(x["scene"], x["question"])[0] for x in rs}
    sc_scores = [pairs[x["id"]]["max_score"] for x in rs]
    add_cov("子领域", sc, len(rs), share_of(len(rs), 600),
            f"unique_intent={len({x['intent'] for x in rs})}; unique_src={len({x['src'] for x in rs})}; unique_root={len({x['root'] for x in rs})}; unique_url={len(urls)}; unique_source_key={len(keys)}; low<0.64={sum(1 for s in sc_scores if s < 0.64)}; median_sim={statistics.median(sc_scores):.4f}")
# 2. q length / a length
ql = Counter(len(tokens(r["question"])) for r in rows)
al = Counter(len(tokens(r["answer"])) for r in rows)
for k in sorted(ql):
    add_cov("词长-问句", f"q_len_{k}", ql[k], share_of(ql[k], 600), "按 validate.py 分词口径（小写、去撇号、[a-z0-9]+ 词元）")
add_cov("词长-问句", "合计<=8", sum(v for k, v in ql.items() if k <= 8), share_of(sum(v for k, v in ql.items() if k <= 8), 600), "软目标：优先 2-8 词")
add_cov("词长-问句", "合计<=11", sum(v for k, v in ql.items() if k <= 11), share_of(sum(v for k, v in ql.items() if k <= 11), 600), "硬上限：最多 11 词")
add_cov("词长-问句", "最小/最大/均值", "", "", f"min={min(ql)}; max={max(ql)}; mean={sum(k*v for k,v in ql.items())/600:.2f}; median={statistics.median([len(tokens(r['question'])) for r in rows])}")
for k in sorted(al):
    add_cov("词长-回答", f"a_len_{k}", al[k], share_of(al[k], 600), "按 validate.py 分词口径")
add_cov("词长-回答", "合计<=14", sum(v for k, v in al.items() if k <= 14), share_of(sum(v for k, v in al.items() if k <= 14), 600), "硬上限：最多 14 词")
add_cov("词长-回答", "最小/最大/均值", "", "", f"min={min(al)}; max={max(al)}; mean={sum(k*v for k,v in al.items())/600:.2f}; median={statistics.median([len(tokens(r['answer'])) for r in rows])}")
# 3. 092 high-frequency words vs H
wc_path = D0 / "092" / "word_coverage.csv"
if wc_path.exists():
    wc = list(csv.DictReader(wc_path.open(encoding="utf-8-sig")))
    wc_sorted = sorted(wc, key=lambda x: -int(float(x["questions"] or 0)))
    q_token_docs = {w: sum(1 for r in rows if w in set(tokens(r["question"]))) for w in [x["word"] for x in wc_sorted[:100]]}
    any_docs = {w: sum(1 for r in rows if (w in set(tokens(r["question"])) or r["root"].lower() == w)) for w in [x["word"] for x in wc_sorted[:100]]}
    for x in wc_sorted[:100]:
        w0 = x["word"]
        add_cov("常用词-092高频对照top100", w0, any_docs[w0], share_of(any_docs[w0], 600),
                f"092_questions={x['questions']}; h_root_count={sum(1 for r in rows if r['root'].lower()==w0)}; h_question_token_count={q_token_docs[w0]}; count=题面含该词或root等于该词")
    # aggregate of 092 top100 words not appearing in H questions/roots
    unseen = [x["word"] for x in wc_sorted[:100] if any_docs[x["word"]] == 0]
    add_cov("常用词-092高频对照top100", "092top100未覆盖词", len(unseen), share_of(len(unseen), 100), "未在 H 题面 token 或 root 中出现：" + ", ".join(unseen[:40]))
# H root frequency
root_counter = Counter(r["root"] for r in rows)
for w0, c in root_counter.most_common():
    add_cov("常用词-H根词频次", w0, c, share_of(c, 600), "input.root 精确值频次")
# high-frequency question tokens
STOP = set("a an the is are was were be been being do does did why how what when where who which that this these those it its to of in on at for from with by as and or but so if then than more most very can could will would should may might not no yes you your my me i we our they them their he she his her there here about into over under up down out off also some any each every all one two three first next last make makes made get gets got have has had use uses used help helps helped because just like often many much little big small long short high low new old good bad same different other onto than".split())
qtok_all = Counter(); qtok_docs = Counter()
for r in rows:
    ts = [t for t in tokens(r["question"]) if t not in STOP]
    qtok_all.update(ts)
    qtok_docs.update(set(ts))
for t0, c in qtok_docs.most_common(80):
    add_cov("高频问句词top80", t0, c, share_of(c, 600), f"出现次数={qtok_all[t0]}; 含该词的题数占比即 share（去停用词后统计）")
# 4. old-question gap proxy
add_cov("近邻分布-相似阈值", "阈值说明", "", "", "h=max(q_sim, a_sim-0.055, j_sim)，MiniLM 教师对 092 combined.csv 7000 行取最高；阈值仅作自查，不等同于逐条语义验收")
for k, v in thresholds.items():
    add_cov("近邻分布-相似阈值", k, v, share_of(v, 600), "max_score 达到该阈值的题数")
low64_all = sum(1 for s in scores if s < 0.64); low60_all = sum(1 for s in scores if s < 0.60); low70_all = sum(1 for s in scores if s < 0.70)
add_cov("旧题缺口-合计", "max_score<0.70", low70_all, share_of(low70_all, 600), "低于关注线；仅作旧题覆盖缺口代理，仍可能有同义改写")
add_cov("旧题缺口-合计", "max_score<0.64", low64_all, share_of(low64_all, 600), "低相似带；仅作旧题覆盖缺口代理，不等同于事实审核")
add_cov("旧题缺口-合计", "max_score<0.60", low60_all, share_of(low60_all, 600), "低相似带")
for sc in scenes_sorted:
    rs = scene_rows[sc]; sc_scores = [pairs[x["id"]]["max_score"] for x in rs]
    n64 = sum(1 for s in sc_scores if s < 0.64); n70 = sum(1 for s in sc_scores if s < 0.70)
    add_cov("旧题缺口-按场景", sc, n64, share_of(n64, len(rs)), f"场景题数={len(rs)}; max_score<0.70={n70}; 中位相似度={statistics.median(sc_scores):.4f}; share=该场景<0.64占比")
# 5. independent observable phenomena
all_intents = {r["intent"] for r in rows}; all_src = {r["src"] for r in rows}; all_roots = {r["root"] for r in rows}
add_cov("独立可观察现象-合计", "all", 600, share_of(600, 600), f"unique_intent={len(all_intents)}; unique_src={len(all_src)}; unique_root={len(all_roots)}; scenes={len(scenes_sorted)}")
for sc in scenes_sorted:
    rs = scene_rows[sc]
    add_cov("独立可观察现象-按场景", sc, len(rs), share_of(len(rs), 600), f"unique_intent={len({x['intent'] for x in rs})}; unique_src={len({x['src'] for x in rs})}; unique_root={len({x['root'] for x in rs})}")
# 6. source stats
add_cov("来源统计", "unique_url_used", len(used_urls), "", "600 行映射后的唯一 URL 数")
add_cov("来源统计", "unique_source_key_used", len(used_keys), "", "mapping.py 中实际被题命中的键数")
add_cov("来源统计", "rows_B_level", src_stats["B"], share_of(src_stats["B"], 600), "检索结果标题/摘要命中（未逐页全文核验）")
add_cov("来源统计", "rows_C_level", src_stats["C"], share_of(src_stats["C"], 600), "已存检索结果未命中，主题背景链接待复核")
add_cov("来源统计", "unique_url_B", len(unique_B), "", "B 级唯一 URL 数")
add_cov("来源统计", "unique_url_C", len(unique_C), "", "C 级唯一 URL 数")
add_cov("来源统计", "distinct_queries_saved", len(queries), "", f"已落盘检索结果中的去重查询数；其中 site: 限定={len(site_queries)}；另有少量早期补充检索未单独落盘（见 REPORT 局限）")
add_cov("来源统计", "result_blocks_saved", blocks, "", "已落盘检索结果块数（含空结果块）")
pub_stats = defaultdict(lambda: {"rows": 0, "urls": set()})
for x in source_rows:
    k = x["publisher"] + " (" + x["publisher_type"] + ")"
    pub_stats[k]["rows"] += 1; pub_stats[k]["urls"].add(x["url"])
for k, v in sorted(pub_stats.items(), key=lambda kv: -kv[1]["rows"]):
    add_cov("来源-发布者", k, v["rows"], share_of(v["rows"], 600), f"unique_url={len(v['urls'])}")
with (EXPORT / "coverage.csv").open("w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["section", "item", "count", "share", "note"], lineterminator="\n"); w.writeheader()
    for x in cov: w.writerow(x)

# ---------- export/rejected.csv ----------
OLD = {
 "S0900392": ("Why is bread dough stretchy?", "Proteins in wheat form a stretchy network.", "食品加工", "简单科普"),
 "L0900418": ("What makes bread smell good?", "Baking creates warm, toasty smells.", "口味辨认", "生活与情绪"),
 "L0900564": ("Why wear a bike helmet?", "It helps protect your head in falls.", "骑车准备", "生活与情绪"),
 "L0900230": ("Why wear cleats?", "Studs help players grip grass.", "鞋与袜", "生活与情绪"),
 "Q00341": ("What does it mean to warm up before sports?", "It means starting with gentle movements before harder exercise.", "团队与比赛", "生活与情绪"),
 "Q00462": ("How does a sail move a boat?", "Wind pushes on the sail, helping drive the boat forward.", "运动与交通", "简单科普"),
 "L0900261": ("What's a swim cap for?", "Keeping hair tucked away while swimming.", "特别场合", "生活与情绪"),
 "S0920823": ("What makes a humming sound near flowers?", "A hummingbird's fast wingbeats can make the air hum.", "飞行和停歇", "简单科普"),
 "S0920701": ("Why do cat eyes glow at night?", "A layer inside each eye reflects light back out.", "家中猫狗", "简单科普"),
 "S089098": ("Why does a compass needle turn?", "Earth acts like a giant magnet that turns the needle.", "看图找路", "简单科普"),
 "S0901110": ("How can magnets help close a fridge?", "A magnetic strip pulls the door seal tight.", "磁力与能量", "简单科普"),
 "S0900689": ("Why does polished metal shine?", "Its smooth surface reflects light clearly.", "金属与玻璃", "简单科普"),
 "S0900790": ("How can paint become a lighter shade?", "Adding white paint makes a tint.", "光线与颜色", "简单科普"),
 "Q00084": ("Why use a ramp?", "A ramp lets you lift something with less force over a longer distance.", "运动与机械", "简单科普"),
}
topic_map = [
 ("S0900392", "厨房变化", "面包面团拉伸性/面筋网络"),
 ("L0900418", "厨房变化", "烤面包香气的来源"),
 ("L0900564", "运动科学", "骑车戴头盔保护头部"),
 ("L0900230", "运动科学", "球鞋鞋钉抓地"),
 ("Q00341", "运动科学", "运动前热身"),
 ("Q00462", "交通", "风推动船帆使船前进"),
 ("L0900261", "运动科学", "游泳帽的用途"),
 ("S0920823", "动物", "蜂鸟振翅使空气嗡嗡响"),
 ("S0920701", "动物", "猫眼夜间发光的原因"),
 ("S089098", "磁力", "地球像磁体使指南针转向"),
 ("S0901110", "磁力", "磁条帮助冰箱门贴紧"),
 ("S0900689", "光", "光滑金属表面反光"),
 ("S0900790", "光", "加白色涂料使颜色变浅"),
]
rej_cols = ["candidate_ref", "question", "answer", "scene", "status", "reason", "related_old_id", "related_old_question", "related_old_answer", "replaced_by"]
rej = []
q84 = OLD["Q00084"]
rej.append(dict(candidate_ref="S0930543-old", question="Why do wheelchairs use long gentle ramps?",
    answer="A longer ramp needs less force to push a wheelchair up.", scene="简单机械", status="剔除-已替换",
    reason="与 092 Q00084 “Why use a ramp?” 同属斜面省力并共享可互换答案；同一知识点只保留最常问的一题，替换为撬棍弯曲端（杠杆）。",
    related_old_id="Q00084", related_old_question=q84[0], related_old_answer=q84[1],
    replaced_by="S0930543: Why does a crowbar have a curved end? | The curved end pries up loads like a lever."))
for i, (oid, sc, desc) in enumerate(topic_map, 1):
    q, a, old_sc, old_dom = OLD[oid]
    rej.append(dict(candidate_ref=f"NOCAND-{i:02d}", question=q, answer="", scene=sc,
        status="剔除-092旧题已覆盖", reason=f"主题“{desc}”在 092 已有同知识点旧题（{oid}，原场景 {old_sc}，原 domain {old_dom}），按旧题缺口优先原则不再收录为 093 候选；answer 留空表示未成稿。",
        related_old_id=oid, related_old_question=q, related_old_answer=a, replaced_by=""))
with (EXPORT / "rejected.csv").open("w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=rej_cols, lineterminator="\n"); w.writeheader()
    for x in rej: w.writerow(x)

# ---------- export/pending_review.csv ----------
pr_cols = ["id", "question", "answer", "scene", "issue_type", "issue", "source_key", "url"]
pr = []
row_by_id = {r["id"]: r for r in rows}
for x in source_rows:
    if x["verification_level"] == "C":
        r = row_by_id[x["id"]]
        pr.append(dict(id=x["id"], question=x["question"], answer=r["answer"], scene=x["scene"],
            issue_type="来源C级待复核",
            issue="来源链接未在已保存检索结果中命中（C级）；需人工核对链接可访问性与具体支撑要点。当前保留为待审候选。",
            source_key=x["source_key"], url=x["url"]))
for r in rows:
    if r["id"] == "S0930370":
        key, _ = mapping.pick(r["scene"], r["question"])
        pr.append(dict(id=r["id"], question=r["question"], answer=r["answer"], scene=r["scene"],
            issue_type="题目/答案科学性与来源待复核",
            issue="题面“四刀直切得到八片”未说明每刀都过中心；答案“每刀增加两片”对第一刀不精确（第一刀只多一片，之后每刀多两片）；映射来源页只覆盖分数入门，不直接支撑切披萨刀数推理。建议复核后改写或剔除。",
            source_key=key, url=mapping.URLS[key][1]))
with (EXPORT / "pending_review.csv").open("w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=pr_cols, lineterminator="\n"); w.writeheader()
    for x in pr: w.writerow(x)

# ---------- stats for REPORT ----------
top = sorted(pairs.values(), key=lambda x: -x["max_score"])[:12]
byid = {r["id"]: r for r in rows}
stats = dict(
    rows=len(rows), scenes=len(scenes_sorted), scene_counts={sc: len(scene_rows[sc]) for sc in scenes_sorted},
    unique_intent=len(all_intents), unique_src=len(all_src), unique_root=len(all_roots),
    q_len={str(k): ql[k] for k in sorted(ql)}, a_len={str(k): al[k] for k in sorted(al)},
    q_mean=round(sum(k*v for k,v in ql.items())/600, 3), a_mean=round(sum(k*v for k,v in al.items())/600, 3),
    q_median=statistics.median([len(tokens(r["question"])) for r in rows]),
    a_median=statistics.median([len(tokens(r["answer"])) for r in rows]),
    q_le8=sum(v for k,v in ql.items() if k <= 8), thresholds=thresholds,
    low64=low64_all, low60=low60_all, low70=low70_all,
    near_flags=len(sim.get("flags", [])),
    diff_count=len(DIFFS), hi_count=sum(1 for p in pairs.values() if p["max_score"] >= 0.70),
    used_urls=len(used_urls), used_keys=len(used_keys), src_rows=src_stats["B"] + src_stats["C"],
    rows_B=src_stats["B"], rows_C=src_stats["C"], urls_B=len(unique_B), urls_C=len(unique_C),
    publishers=sorted([(k, v["rows"], len(v["urls"])) for k, v in pub_stats.items()], key=lambda x: -x[1]),
    saved_blocks=blocks, distinct_queries=len(queries), site_queries=len(site_queries),
    rejected_rows=len(rej), pending_rows=len(pr),
    top=[dict(id=p["id"], scene=byid[p["id"]]["scene"], question=p["question"], answer=p["answer"],
              max_score=p["max_score"], near_id=p["near_id"], near_q=p["near_q"], near_a=p["near_a"]) for p in top],
    url_counts=len(mapping.URLS), mapping_keys=len(mapping.URLS),
)
(WORK / "final_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), "utf-8")

# evidence index trimmed for export/scripts/data
ev_export = {}
for k, v in idx.items():
    ev_export[k] = dict(link=v["link"], title=v["title"], snippet=v["snippet"][:400], content=v["content"][:800], q=v["q"])
data_out = EXPORT / "scripts" / "data"
data_out.mkdir(parents=True, exist_ok=True)
(data_out / "source_evidence_index.json").write_text(json.dumps(ev_export, ensure_ascii=False), "utf-8")
(data_out / "draft_all.json").write_text(json.dumps(rows, ensure_ascii=False), "utf-8")

print(json.dumps({k: stats[k] for k in ("rows", "scenes", "used_urls", "used_keys", "rows_B", "rows_C", "urls_B", "urls_C", "low64", "low60", "low70", "near_flags", "rejected_rows", "pending_rows", "distinct_queries", "site_queries")}, ensure_ascii=False, indent=1))
print("thresholds", thresholds)
