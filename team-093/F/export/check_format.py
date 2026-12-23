# -*- coding: utf-8 -*-
"""F format checker: 092 old library + 093 G/H new rows.
Checks columns, ids, normalization, keyword, word counts, domain, answer form,
question-answer fit, commonness, age proxies, repeated sentence frames and pronunciation.
Read-only on 092/G/H; writes only under 093/F/export.
Usage: python -B check_format.py [--no-phon]
"""
import csv, io, sys, re, json, collections, subprocess, concurrent.futures as cf
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
F = Path(__file__).resolve().parents[1]
D0 = F.parents[1]
EX = F / "export"
EX.mkdir(exist_ok=True)
EXE = F.parents[6] / "build027_zd_ascii" / "scripts" / "gen_tts_ids.exe"
COLS = ["id", "question", "answer", "intent", "domain", "scene", "root", "keyword"]
WORD = re.compile(r"[a-z0-9]+")
APOS = chr(39)
def load(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))
def norm(t):
    return " ".join(WORD.findall(t.lower().replace(chr(8217), "").replace(APOS, "")))
def toks(t):
    return WORD.findall(t.lower().replace(chr(8217), "").replace(APOS, ""))
STOP = set("a an the is are was were be am do does did can could will would should have has had i you he she it we they me my your our their this that these those to of in on at for with and or but not no yes so if then than as from by about into over under what why how when where who which whose".split())
ADULT = ["permission", "responsible", "consequence", "appropriate", "situation", "immediately", "definitely", "absolutely", "important", "necessary", "particular", "individual", "environment", "temperature", "experiment", "electricity", "measurement"]
YN = ("is ", "are ", "can ", "could ", "do ", "does ", "did ", "should ", "would ", "will ", "have ", "has ", "am ", "was ", "were ", "may ", "must ")
def flags_for(r, src, old_norm_q, old_norm_a, old_intents, wc):
    f = []
    q, a = r["question"], r["answer"]
    if not q.isascii() or not a.isascii(): f.append("non_ascii")
    qt, at = toks(q), toks(a)
    if not qt or not at: f.append("empty_text")
    if len(qt) > 11: f.append("q_words>11")
    if len(qt) > 8: f.append("q_words_soft>8")
    if len(at) > 14: f.append("a_words>14")
    if len(at) < 4: f.append("a_words<4")
    if a.strip().endswith("?"): f.append("answer_is_question")
    if q.strip()[-1:] not in ("?", ".", "!"): f.append("q_no_end_mark")
    k = r["keyword"].strip().lower()
    if k not in qt: f.append("keyword_not_in_question")
    if k in STOP: f.append("keyword_is_stopword")
    if r["root"].strip() != r["root"].strip().lower() or " " in r["root"].strip(): f.append("root_not_single_lower")
    if src != "092" and norm(q) in old_norm_q: f.append("dup_question_vs_092")
    if src != "092" and norm(a) in old_norm_a: f.append("dup_answer_vs_092")
    if src != "092" and r["intent"].strip() in old_intents: f.append("dup_intent_vs_092")
    if src != "092" and r["domain"].strip() == "圣诞与万圣": f.append("new_item_holiday")
    ql = q.strip().lower()
    if ql.startswith(YN) and not re.match(r"^(yes|no)\b", a.strip().lower()): f.append("yn_question_non_yn_answer")
    if not ql.startswith(YN) and re.match(r"^(yes|no)\b", a.strip().lower()): f.append("wh_question_yn_answer")
    qc = {stem(t) for t in qt if t not in STOP}
    ac = {stem(t) for t in at if t not in STOP}
    if qc and not (qc & ac): f.append("no_content_overlap")
    rare = [t for t in qt if wc.get(t, 0) == 0]
    if len(rare) >= 2: f.append("rare_words>=2:" + ",".join(sorted(rare)))
    longw = [t for t in at if len(t) >= 11]
    if longw: f.append("long_answer_word:" + ",".join(sorted(set(longw))))
    hit = [w for w in ADULT if w in at]
    if hit: f.append("adult_word:" + ",".join(hit))
    return f
def stem(t):
    for suf in ("ing", "ed", "es", "s", "ly"):
        if t.endswith(suf) and len(t) - len(suf) >= 3:
            return t[: -len(suf)]
    return t
def frames(rows):
    c3 = collections.Counter(); c4 = collections.Counter()
    for r in rows:
        t = toks(r["question"])
        if len(t) >= 3: c3[" ".join(t[:3])] += 1
        if len(t) >= 4: c4[" ".join(t[:4])] += 1
    return c3, c4
def phon(text):
    out = subprocess.check_output([str(EXE), text], creationflags=subprocess.CREATE_NO_WINDOW).decode()
    ids = list(map(int, out.split("IDS ")[1].split()))
    oov = int(re.search(r"oov=(\d+)", out)[1])
    ok = (not oov) and 4 < len(ids) <= 128 and ids[0] == 1 and ids[-1] == 2 and min(ids) > 0 and max(ids) < 256
    return oov, len(ids), int(ok)
def main():
    do_phon = "--no-phon" not in sys.argv
    wc = {r["word"]: int(r["questions"]) for r in load(D0 / "092" / "word_coverage.csv")}
    sets = {"092": load(D0 / "092" / "content" / "combined.csv"),
            "G": load(D0 / "093" / "G" / "export" / "input.csv"),
            "H": load(D0 / "093" / "H" / "export" / "input.csv")}
    old = sets["092"]
    old_norm_q = {norm(r["question"]) for r in old}
    old_norm_a = {norm(r["answer"]) for r in old}
    old_intents = {r["intent"].strip() for r in old}
    report = {}
    rows_out = []
    for src, rows in sets.items():
        cols = list(rows[0].keys())
        report[src] = {"rows": len(rows), "cols_ok": cols == COLS, "cols": cols}
        ids = [r["id"] for r in rows]
        report[src]["id_unique"] = len(set(ids)) == len(ids)
        nq = [norm(r["question"]) for r in rows]
        na = [norm(r["answer"]) for r in rows]
        ni = [r["intent"].strip() for r in rows]
        report[src]["norm_q_unique"] = len(set(nq)) == len(nq)
        report[src]["norm_a_unique"] = len(set(na)) == len(na)
        report[src]["intent_unique"] = len(set(ni)) == len(ni)
        report[src]["domains"] = dict(collections.Counter(r["domain"] for r in rows))
        report[src]["q_words"] = dict(sorted(collections.Counter(len(toks(r["question"])) for r in rows).items()))
        report[src]["a_words"] = dict(sorted(collections.Counter(len(toks(r["answer"])) for r in rows).items()))
        c3, c4 = frames(rows)
        report[src]["top_frames3"] = c3.most_common(8)
        report[src]["frames4_repeat>=3"] = sorted([(k, v) for k, v in c4.items() if v >= 3], key=lambda x: -x[1])[:20]
        fl = collections.Counter()
        for r in rows:
            fs = flags_for(r, src, old_norm_q, old_norm_a, old_intents, wc)
            for x in fs: fl[x.split(":")[0]] += 1
            if fs: rows_out.append({"src": src, "id": r["id"], "flags": ";".join(fs)})
        report[src]["flag_counts"] = dict(fl)
    if do_phon:
        new = [("G", r) for r in sets["G"]] + [("H", r) for r in sets["H"]]
        tasks = [(src, r["id"], "answer", r["answer"]) for src, r in new] + [(src, r["id"], "question", r["question"]) for src, r in new]
        bad = []
        with cf.ThreadPoolExecutor(max_workers=8) as pool:
            futs = {pool.submit(phon, t[3]): t for t in tasks}
            for fut, t in futs.items():
                try:
                    oov, n, ok = fut.result()
                except Exception as ex:
                    bad.append((t[0], t[1], t[2], "error:" + repr(ex)[:60])); continue
                if not ok: bad.append((t[0], t[1], t[2], "oov=%d len=%d" % (oov, n)))
        report["phon_checked"] = len(tasks)
        report["phon_bad"] = bad[:50]
        report["phon_bad_count"] = len(bad)
        with open(EX / "phon_bad.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f); w.writerow(["src", "id", "field", "issue"]); w.writerows(bad)
    with open(EX / "format_flags.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["src", "id", "flags"]); w.writeheader(); w.writerows(rows_out)
    json.dump(report, open(EX / "format_report.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(report, ensure_ascii=False, indent=1)[:6000])
if __name__ == "__main__":
    main()
