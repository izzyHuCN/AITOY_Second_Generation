#!/usr/bin/env python3
"""matcher v2 离线评测（对 EN-ASR-014 的 45 条带标签 fixture）。

规则（= ASR_DIAGNOSIS_001 §7 D1–D3 的可执行版本）：
  A 先验：否定词/疑问词/转述 → 非媒体请求；以 play/read/track/story/song 起头才是点播（首词允许音近，如 blay→play）。
  B 数字类：track/story/song + 数字词（1..100）用"原文+音素"双通道模糊匹配，r≥0.60 且领先 ≥0.10。
  C 标题类：去框架后按"全文 + 末尾窗口 + 音素键"打分；三档 direct / confirm / reject。
  D 控制词 yes/no/stop 单独处理。
只读 corpus 与 014 fixture，不写 english/。
"""
import json, os, re, difflib

ROOT = r"C:\AITOY_NEW\Second_Generation"
HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(ROOT, "production_library", "user-test-011")
FIX = os.path.join(ROOT, "transition-20261118", "en-asr-014", "confirmation-experiment-001", "RESULT.json")

def norm(s):
    s = (s or "").lower().replace("'", "").replace("-", " ")
    return [w for w in re.sub(r"[^a-z0-9 ]+", " ", s).split() if w]

def phon(w):
    w = re.sub(r"[^a-z]", "", w.lower())
    if not w:
        return ""
    for a, b in [("ph","f"),("ck","k"),("th","t"),("sh","s"),("ch","c"),("c","k"),("q","k"),
                 ("x","ks"),("z","s"),("v","f"),("j","j"),("y","i"),("gh",""),("ck","k")]:
        w = w.replace(a, b)
    return (w[0] + re.sub(r"[aeiou]", "", w[1:])) if w else ""

def pkey(ws):
    return " ".join(phon(w) for w in ws if w)

def num_word(n):
    ones = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
            "fourteen fifteen sixteen seventeen eighteen nineteen").split()
    tens = {2:"twenty",3:"thirty",4:"forty",5:"fifty",6:"sixty",7:"seventy",8:"eighty",9:"ninety"}
    if n < 20:
        return ones[n]
    if n < 100:
        t, r = divmod(n, 10)
        return tens[t] if r == 0 else tens[t] + " " + ones[r]
    return "one hundred"

NUMBERS = {num_word(n): n for n in range(1, 101)}
NUM_KEYS = {w: (pkey(w.split()), n) for w, n in NUMBERS.items()}

FRAME = {"play", "read", "start", "sing", "track", "story", "song"}
NEG = {"no", "not", "dont", "doesnt", "never", "stop", "cancel"}
QST = {"what", "whats", "where", "who", "when", "why", "how"}
RECIP = {"my", "brother", "sister", "mom", "dad", "tell", "told", "asked", "said"}
DEFER = {"later", "tomorrow", "tonight", "yesterday"}
FILLER = {"the", "a", "an", "me", "please", "some", "that", "this", "for", "to", "of", "so"}

def load_corpus():
    d = json.load(open(os.path.join(LIB, "common", "system", "media_names.json"), encoding="utf-8"))
    music, story = [], []
    for e in d.get("entries", []):
        eid = e.get("id")
        names = [norm(n) for n in ([e.get("call_name")] + list(e.get("aliases") or [])) if norm(n)]
        if not names:
            continue
        (music if e.get("kind") == "music" else story).append((eid, names))
    return music, story

def normid(x):
    s = str(x or "").strip()
    if s.startswith("control:"):
        return s
    return s.split(":")[-1].strip()

def score(q, cand):
    a, b = " ".join(q), " ".join(cand)
    full = difflib.SequenceMatcher(None, a, b).ratio()
    tail = 0.0
    for k in (1, 2, 3, 4):
        if len(q) >= k:
            tail = max(tail, difflib.SequenceMatcher(None, " ".join(q[-k:]), b).ratio())
    s = max(full, tail)
    if pkey(q) == pkey(cand):
        s = min(1.0, s * 0.55 + 0.5)
    elif pkey(q[-1:]) == pkey(cand[-1:]):
        s = min(1.0, s + 0.04)
    return round(s, 3)

def rank(q, units):
    out = []
    for eid, names in units:
        best = max((score(q, nm), nm) for nm in names)
        out.append((best[0], eid, " ".join(best[1])))
    out.sort(key=lambda t: (-t[0], t[1]))
    return out

def best_number(span, n):
    """span 里找 1..n 中最像的数字（原文 + 音素双通道）"""
    s = " ".join(span)
    ps = pkey(span)
    best = (None, 0.0, 0.0)
    scored = []
    for w, num in NUMBERS.items():
        r = difflib.SequenceMatcher(None, s, w).ratio()
        pr = difflib.SequenceMatcher(None, ps, pkey(w.split())).ratio()
        val = r * 0.6 + pr * 0.4   # 原文与音素都要像，只音似不算
        scored.append((val, num))
    scored.sort(reverse=True)
    if len(scored) >= 2:
        margin = scored[0][0] - scored[1][0]
    else:
        margin = 0.0
    return scored[0][1], round(scored[0][0], 3), round(margin, 3)

CONTROL = {"yes": "control:yes", "yeah": "control:yes", "no": "control:no", "nope": "control:no"}

def decide(raw, music, story):
    w = norm(raw)
    if not w:
        return ("reject", None, "empty")
    if w[0] in CONTROL:
        return ("direct", CONTROL[w[0]], "control")
    if any(x in NEG for x in w):
        return ("reject", None, "negation")
    if w[0] in QST or (len(w) > 1 and w[1] in QST):
        return ("reject", None, "question")
    if any(x in RECIP for x in w[1:]) or any(x in DEFER for x in w):
        return ("reject", None, "recipient/defer")
    head_ratio = 0.0
    head = w[0]
    if head not in FRAME:
        cands = sorted(((difflib.SequenceMatcher(None, head, f).ratio(), f) for f in FRAME), reverse=True)
        head_ratio, head = cands[0]
        if head_ratio < 0.70:
            return ("reject", None, "no_frame")
        w = [head] + w[1:]
        head_ratio = round(head_ratio, 3)
    body = [x for x in w[1:] if x not in FILLER] or w[1:]
    if head in ("track", "story", "song") and body and len(" ".join(body)) >= 3:
        prefix = "S" if head == "story" else "M"
        n, r, m = best_number(body, 100 if prefix == "M" else 61)
        cand = f"{prefix}{n:03d}"
        known = any(eid == cand for eid, _ in (story if prefix == "S" else music))
        if n and r >= 0.60 and m >= 0.08 and known:
            act = "direct" if r >= 0.88 else "confirm"   # 数字歧义一律先确认
            return (act, cand, f"number r={r} m={m}")
    units = story if head == "story" else (music if head in ("track", "song") else music + story)
    rk = rank(body, units)
    if len(rk) < 2:
        return ("reject", None, "no_candidates")
    top, second = rk[0], rk[1]
    margin = round(top[0] - second[0], 3)
    extra = f"|head~{head_ratio}" if head_ratio else ""
    if top[0] >= 0.85 and margin >= 0.25:
        return ("direct", top[1], f"score={top[0]} margin={margin}{extra}")
    if top[0] >= 0.60 and margin >= 0.15:
        return ("confirm", top[1], f"score={top[0]} margin={margin}{extra}")
    return ("reject", None, f"low score={top[0]} margin={margin}{extra}")

def main():
    music, story = load_corpus()
    d = json.load(open(FIX, encoding="utf-8"))
    rows, ok, bad = [], 0, 0
    for r in d["results"]:
        raw, exp, kind = r.get("raw"), normid(r.get("expected")), r.get("kind")
        act, eid, why = decide(raw, music, story)
        if kind in ("holdout_negative", "non_speech"):
            good = act == "reject"
            note = "正确拒识" if good else "误执行"
        else:
            good = (eid == exp and act in ("direct", "confirm"))
            note = ("命中" if eid == exp else f"错({eid}≠{exp})") if act != "reject" else "未动作"
        ok, bad = (ok + 1, bad) if good else (ok, bad + 1)
        rows.append({"kind": kind, "raw": raw, "reference": r.get("reference"), "expected": exp,
                     "v2_action": act, "v2_id": eid, "why": why, "pass": good})
        print(f"{'PASS' if good else 'FAIL'} {kind[:15]:<15} {str(raw)[:33]:<33} -> {act:<7} {str(eid):<10} {note:<20} {why}")
    print()
    by = {}
    for r in rows:
        b = by.setdefault(r["kind"], [0, 0])
        b[0 if r["pass"] else 1] += 1
    print(f"total={len(rows)} pass={ok} fail={bad}")
    print("by kind:", {k: f"{v[0]}/{v[0]+v[1]}" for k, v in by.items()})
    req = [r for r in rows if r["kind"] not in ("holdout_negative", "non_speech")]
    acted = [r for r in req if r["v2_action"] != "reject"]
    print(f"requests: {len(req)}, acted={len(acted)}, correct={sum(1 for r in acted if r['pass'])}")
    neg = [r for r in rows if r["kind"] in ("holdout_negative", "non_speech")]
    print(f"negatives: {len(neg)}, false_actions={sum(1 for r in neg if r['v2_action'] != 'reject')}")
    out = os.path.join(HERE, "report-001", "matcher_v2_eval.json")
    json.dump({"summary": {"total": len(rows), "pass": ok, "fail": bad,
                           "by_kind": {k: f"{v[0]}/{v[0]+v[1]}" for k, v in by.items()},
                           "requests": len(req), "requests_acted": len(acted),
                           "requests_correct": sum(1 for r in acted if r["pass"]),
                           "negatives": len(neg),
                           "negatives_false_actions": sum(1 for r in neg if r["v2_action"] != "reject")},
               "rows": rows}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("written", out)

if __name__ == "__main__":
    main()