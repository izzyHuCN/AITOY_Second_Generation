#!/usr/bin/env python3
"""recall_margin.py：把匹配拆成 三个域（music / story / intent）分别打分，报 top3 与 margin。

假设：失败主因是"跨域混匹配 + 绝对阈值"，不是声学。
检验：域内 top1 是否命中 + top1-top2 的 margin 是否足以支撑"直接播"或"需确认"。
只读 production_library，不写 english/。
"""
import json, os, re, glob, difflib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = r"C:\AITOY_NEW\Second_Generation"
CAP = json.load(open(os.path.join(HERE, "report-001", "captures.json"), encoding="utf-8"))
LIB = os.path.join(ROOT, "production_library", "user-test-011")

def norm(s):
    s = (s or "").lower().replace("'", "").replace("-", " ")
    return [w for w in re.sub(r"[^a-z0-9 ]+", " ", s).split() if w]

def phon(w):
    w = re.sub(r"[^a-z]", "", w.lower())
    if not w:
        return ""
    for a, b in [("ph","f"),("ck","k"),("th","0"),("sh","x"),("ch","x"),("c","k"),("q","k"),
                 ("x","ks"),("z","s"),("v","f"),("w","v"),("j","x"),("y","i")]:
        w = w.replace(a, b)
    return (w[0] + re.sub(r"[aeiou]", "", w[1:]))[:7] if w else ""

def pkey(ws):
    return " ".join(phon(w) for w in ws if w)

def score(q, c):
    a, b = " ".join(q), " ".join(c)
    r_full = difflib.SequenceMatcher(None, a, b).ratio()
    # 尾部内容词窗口（点播类句子里标题基本在末尾）
    best_tail = 0.0
    for k in (1, 2, 3, 4):
        if len(q) >= k:
            qa = " ".join(q[-k:])
            best_tail = max(best_tail, difflib.SequenceMatcher(None, qa, b).ratio())
    phon_bonus = 0.12 if pkey(q[-2:]) and pkey(q[-2:]) in {" ".join(c)} else 0.0
    if pkey(q) == pkey(c):
        phon_bonus = 0.3
    return round(min(1.0, max(r_full, best_tail) * 1.0 + phon_bonus), 3)

domains = {}

# music
mn = json.load(open(os.path.join(LIB, "common", "system", "media_names.json"), encoding="utf-8"))
music, story = [], []
for e in mn.get("entries", []):
    names = [e.get("call_name")] + list(e.get("aliases") or [])
    tgt = music if e.get("kind") == "music" else story
    for nm in names:
        w = norm(nm)
        if len(w) >= 2:
            tgt.append((f"{e.get('id')}:{e.get('call_name')}", w))
domains["music"] = music
domains["story"] = story

# intent：预编话术
intents = []
for p in glob.glob(os.path.join(LIB, "common", "system", "*.json")):
    try:
        d = json.load(open(p, encoding="utf-8"))
    except Exception:
        continue
    def walk(o, depth=0):
        if depth > 6:
            return
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ("phrase", "text", "question", "prompt") and isinstance(v, str) and v.strip():
                    w = norm(v)
                    if 1 <= len(w) <= 14:
                        intents.append((v.strip()[:40], w))
                walk(v, depth + 1)
        elif isinstance(o, list):
            for v in o:
                walk(v, depth + 1)
    walk(d)
domains["intent"] = intents
print({k: len(v) for k, v in domains.items()})

GT = {
 "play hone califonnia": ("music", "Hotel California"), "blay home tow california": ("music", "Hotel California"),
 "play hunaeu califonnia": ("music", "Hotel California"), "play honta canifuia": ("music", "Hotel California"),
 "play hotel califonnia": ("music", "Hotel California"),
 "play a fair tree": ("story", "The Fir Tree"), "play de lito match grow": ("story", "The Little Match Girl"),
 "play the peach boy": ("story", "The Peach Boy"),
 "what is cremas": ("intent", "christmas"), "wadees cresmas": ("intent", "christmas"),
 "what is christmas": ("intent", "christmas"), "w christmas": ("intent", "christmas"),
}
rows = []
for it in CAP["items"]:
    tr = (it.get("transcript") or "").strip()
    q = norm(tr)
    if not q:
        continue
    per = {}
    for dom, cands in domains.items():
        scored = sorted(((score(q, w), lab) for lab, w in cands), reverse=True)
        per[dom] = [{"label": l, "score": s} for s, l in scored[:3]]
        per[dom].append({"margin": round(per[dom][0]["score"] - per[dom][1]["score"], 3)})
    gt = GT.get(tr)
    verdict = "-"
    if gt:
        dom, want = gt
        hits = [c for c in per[dom][:3] if want.lower() in c["label"].lower()]
        verdict = f"R@{[i for i,c in enumerate(per[dom][:3]) if want.lower() in c['label'].lower()][0]+1}" if hits else "MISS"
    rows.append({"transcript": tr, "gt": gt, "verdict": verdict, "per_domain": per})

print(f"{'transcript':<30} {'gt':<10} {'verdict':<6} music_top1 / story_top1 / intent_top1")
for r in rows:
    g = r["gt"][0] if r["gt"] else "-"
    m = r["per_domain"]["music"][0]; s = r["per_domain"]["story"][0]; i = r["per_domain"]["intent"][0]
    if r["gt"]:
        print(f"{r['transcript'][:30]:<30} {g:<10} {r['verdict']:<6} "
              f"M={m['label'][:18]}({m['score']:.2f}) S={s['label'][:18]}({s['score']:.2f}) I={i['label'][:22]}({i['score']:.2f})")
out = os.path.join(HERE, "report-001", "recall_margin.json")
json.dump({"domains": {k: len(v) for k, v in domains.items()}, "rows": rows},
          open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("written", out)
