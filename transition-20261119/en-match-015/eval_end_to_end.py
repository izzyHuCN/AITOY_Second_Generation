#!/usr/bin/env python3
"""端到端评测：真实 HolidayDialogue + Router 跑 EN-ASR-014 的 45 条 fixture。

不是原型打分器，而是 english/ 实际代码：每条用全新 dialogue 实例调 route(asr_final)，
记录最终 decision / 是否真的播放 / 是否要求确认。
用法： python eval_end_to_end.py [--json OUT]
"""
import argparse, json, os, sys, io, contextlib

ROOT = r"C:\AITOY_NEW\Second_Generation"
CARD = os.path.join(ROOT, "production_library", "user-test-011")
FIX = os.path.join(ROOT, "transition-20261118", "en-asr-014",
                   "confirmation-experiment-001", "RESULT.json")
sys.path.insert(0, os.path.join(ROOT, "english"))
from holiday_dialogue import HolidayDialogue  # noqa: E402

PLAY = ("media.exact", "media.confirmed", "media.catalog_number")


def load_fixtures():
    doc = json.load(open(FIX, encoding="utf8"))
    for key in ("results", "fixtures", "cases", "utterances", "rows"):
        if isinstance(doc.get(key), list):
            return doc[key]
    raise SystemExit("fixture list not found; keys=%r" % list(doc))


def classify(result):
    decision = str(result.get("decision", ""))
    mid = result.get("story_id") or result.get("music_id")
    if decision in PLAY and mid:
        return "play", mid
    if decision == "media.name_confirmation":
        proposed = result.get("proposed_media") or []
        return "confirm", (proposed[0]["id"] if proposed else None)
    return "reject", None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    args = ap.parse_args()
    rows = load_fixtures()
    out, counts = [], {}
    for row in rows:
        raw = row.get("raw") or row.get("text") or ""
        kind = row.get("kind", "?")
        expected = (row.get("expected") or "").split(":")[-1] or None
        with contextlib.redirect_stdout(io.StringIO()):
            d = HolidayDialogue(card_root=CARD, holiday="christmas")
            try:
                res = d.route(raw, input_mode="asr_final")
            except Exception as exc:  # noqa: BLE001
                res = {"decision": "EXCEPTION:" + type(exc).__name__, "error": str(exc)}
        action, got = classify(res)
        if action == "play":
            ok = bool(expected) and got == expected
        elif action == "confirm":
            ok = bool(expected) and got == expected  # 问对了也算解决，只是多一轮
        else:
            ok = expected is None  # 负例/非语音：不播即正确
        rec = {"kind": kind, "raw": raw, "reference": row.get("reference"),
               "expected": expected, "decision": res.get("decision"),
               "action": action, "got": got, "ok": ok,
               "text": res.get("text") if action == "reject" else None}
        out.append(rec)
        counts.setdefault(kind, {"n": 0, "play_ok": 0, "play": 0, "confirm": 0, "reject": 0})
        c = counts[kind]
        c["n"] += 1
        c[action] += 1
        if action == "play" and ok:
            c["play_ok"] += 1
    print("| kind | n | play_ok | play | confirm | reject |")
    for kind, c in counts.items():
        print("| %s | %d | %d | %d | %d | %d |" % (kind, c["n"], c["play_ok"], c["play"], c["confirm"], c["reject"]))
    req = [r for r in out if r["kind"] in ("historical_user", "holdout_request")]
    neg = [r for r in out if r["kind"] in ("holdout_negative", "non_speech")]
    print()
    exact_ok = sum(1 for r in req if r["action"] == "play" and r["ok"])
    conf_ok = sum(1 for r in req if r["action"] == "confirm" and r["ok"])
    print("requests: %d, exact_play_correct=%d, confirm_correct=%d, confirm_wrong=%d, reject=%d, played_wrong=%d, resolved=%d"
          % (len(req), exact_ok, conf_ok,
             sum(1 for r in req if r["action"] == "confirm" and not r["ok"]),
             sum(1 for r in req if r["action"] == "reject"),
             sum(1 for r in req if r["action"] == "play" and not r["ok"]),
             exact_ok + conf_ok))
    print("negatives: %d, false_play=%d, confirm=%d"
          % (len(neg), sum(1 for r in neg if r["action"] == "play"),
             sum(1 for r in neg if r["action"] == "confirm")))
    print()
    for r in out:
        if not r["ok"]:
            print("MISS %-16s %-34r -> %-22s %s" % (r["kind"], r["raw"], r["decision"],
                  ("got " + str(r["got"])) if r["got"] else (r["text"] or "")[:40]))
    if args.json:
        json.dump({"counts": counts, "rows": out}, open(args.json, "w", encoding="utf8"),
                  ensure_ascii=False, indent=1)
        print("\nwritten", args.json)


if __name__ == "__main__":
    main()
