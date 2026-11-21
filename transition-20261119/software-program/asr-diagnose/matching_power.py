#!/usr/bin/env python3
"""matching_power v2：用真实产品语料（user-test-011 的 media_names + 故事索引 + 1000 classics 清单）
对照 26 条真实转写，量化 exact / difflib / 音素键 三种匹配各能命中多少。

只读 production_library / transition-*，不写 english/。
"""
import json, os, re, glob, difflib, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = r"C:\AITOY_NEW\Second_Generation"
CAP = json.load(open(os.path.join(HERE, "report-001", "captures.json"), encoding="utf-8"))

def norm(s):
    s = (s or "").lower().replace("'", "").replace("-", " ")
    return re.sub(r"[^a-z0-9 ]+", " ", s).split()

def phon(w):
    w = re.sub(r"[^a-z]", "", (w or "").lower())
    if not w:
        return ""
    for a, b in [("ph","f"),("ck","k"),("th","0"),("sh","x"),("ch","x"),("c","k"),("q","k"),
                 ("x","ks"),("z","s"),("v","f"),("w","v"),("j","x"),("y","i"),("gh","")]:
        w = w.replace(a, b)
    if not w:
        return ""
    return (w[0] + re.sub(r"[aeiou]", "", w[1:]))[:7]

def pkey(words):
    return " ".join(phon(w) for w in words if w)

# ---- 语料 1：现役卡 media_names（music + story 的 call_name/aliases）
corpus = {}
mn = os.path.join(ROOT, "production_library", "user-test-011", "common", "system", "media_names.json")
if os.path.exists(mn):
    d = json.load(open(mn, encoding="utf-8"))
    for e in d.get("entries", []):
        label = f"{e.get('kind')}:{e.get('id')}:{e.get('call_name')}"
        for nm in [e.get("call_name")] + list(e.get("aliases") or []):
            if nm and norm(nm):
                corpus.setdefault(label, set()).add(nm)
print("media_names entries:", len(corpus))

# ---- 语料 2：现役卡故事索引标题
story_dir = os.path.join(ROOT, "production_library", "user-test-011", "common", "stories")
for p in glob.glob(os.path.join(story_dir, "*.index.json")):
    try:
        d = json.load(open(p, encoding="utf-8"))
    except Exception:
        continue
    for key in ("title", "call_name"):
        if isinstance(d.get(key), str):
            corpus.setdefault(f"story:{os.path.basename(p)}", set()).add(d[key])
    for a in (d.get("aliases") or []):
        if isinstance(a, str):
            corpus.setdefault(f"story:{os.path.basename(p)}", set()).add(a)

# ---- 语料 3：1000 classics 草稿标题
classics = {}
for pat in ("transition-20261118/en-world-classics-1000/*.json",
            "transition-20261117/en-library-1000/*.json",
            "transition-20261118/en-world-classics-review-005/*.json"):
    for p in glob.glob(os.path.join(ROOT, pat)):
        try:
            d = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        def walk(o, depth=0):
            if depth > 6:
                return
            if isinstance(o, dict):
                if isinstance(o.get("title"), str):
                    classics[o["title"]] = p
                for v in o.values():
                    walk(v, depth + 1)
            elif isinstance(o, list):
                for v in o:
                    walk(v, depth + 1)
        walk(d)
print("classics titles:", len(classics))

# ---- 拍平索引
index = []   # (label, normalized_words, phonkey, raw)
for label, names in corpus.items():
    for nm in names:
        w = norm(nm)
        if len(w) >= 2:
            index.append((label, w, pkey(w), nm))
for title in classics:
    w = norm(title)
    if len(w) >= 2:
        index.append(("classics:" + title, w, pkey(w), title))
print("index size:", len(index))

targets = ["hotel california", "little match girl", "fir tree", "peach boy", "christmas"]
print("-- 目标是否在语料中 --")
for t in targets:
    hit = [lab for lab, w, k, raw in index if norm(t) == w]
    print(f"  {t!r}: {hit[:3] if hit else 'NOT IN CORPUS'}")

rows = []
for it in CAP["items"]:
    tr = it.get("transcript") or ""
    tw = norm(tr)
    if not tw:
        continue
    tk = pkey(tw)
    exact = None; best = None; phonhit = None
    for lab, nw, nk, raw in index:
        if tw == nw:
            exact = lab
        r = difflib.SequenceMatcher(None, " ".join(tw), " ".join(nw)).ratio()
        if best is None or r > best[1]:
            best = (lab, round(r, 3), raw)
        if phonhit is None and (nk == tk or nk.split()[-1:] == tk.split()[-1:]):
            phonhit = (lab, raw)
    rows.append({"transcript": tr, "exact": exact,
                 "fuzzy": {"label": best[0], "ratio": best[1], "name": best[2]} if best else None,
                 "phonetic": {"label": phonhit[0], "name": phonhit[1]} if phonhit else None})

def cnt(f):
    return sum(1 for r in rows if f(r))
c = {"rows": len(rows),
     "exact": cnt(lambda r: r["exact"]),
     "fuzzy85": cnt(lambda r: r["fuzzy"] and r["fuzzy"]["ratio"] >= 0.85),
     "fuzzy70": cnt(lambda r: r["fuzzy"] and r["fuzzy"]["ratio"] >= 0.70),
     "phonetic": cnt(lambda r: r["phonetic"]),
     "any70orphon": cnt(lambda r: r["exact"] or (r["fuzzy"] and r["fuzzy"]["ratio"] >= 0.70) or r["phonetic"])}
print(json.dumps(c, indent=1))
for r in rows:
    f = r["fuzzy"] or {}
    ph = r["phonetic"] or {}
    print(f"  {r['transcript'][:32]:<32} ex={str(r['exact'])[:18]:<18} fz={f.get('ratio')} {str(f.get('name'))[:22]:<22} ph={str(ph.get('name'))[:22]}")
out = os.path.join(HERE, "report-001", "matching.json")
json.dump({"counts": c, "rows": rows, "index_size": len(index),
           "corpus": {"media": len(corpus), "classics": len(classics)}},
          open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("written", out)
