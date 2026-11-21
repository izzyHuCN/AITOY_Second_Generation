#!/usr/bin/env python3
"""Offline evaluation of the holiday-word repair (EN-MATCH-016).

Runs the real HolidayDialogue in asr_final mode with both holiday packs loaded.
POS: a damaged holiday question must reach that holiday's meaning topic.
NEG: anything else must not be turned into a holiday meaning answer.
Writes eval/result.json; exits 1 on any failed case. No devices, TTS or network.
"""
import json, pathlib, sys

ROOT = pathlib.Path(r"C:\AITOY_NEW\Second_Generation")
sys.path.insert(0, str(ROOT / "english"))
from holiday_dialogue import HolidayDialogue

CARD = ROOT / "production_library/user-test-011"

POS = [
    ("card", "what is craz mas", "christmas"),
    ("card", "what is cremas", "christmas"),
    ("card", "wadees cresmas", "christmas"),
    ("card", "wat is crez mass", "christmas"),
    ("card", "w is craz mass", "christmas"),
    ("card", "wot cras mas", "christmas"),
    ("card", "what is craz mass", "christmas"),
    ("card", "what is crisms", "christmas"),
    ("card", "what is crismas", "christmas"),
    ("card", "why do people celebrate craz mas", "christmas"),
    ("card", "tell me about craz mas", "christmas"),
    ("card", "what does craz mas mean", "christmas"),
    ("card", "what is holloween", "halloween"),
    ("card", "what is hallowen", "halloween"),
    ("card", "tell me about hallowen", "halloween"),
    ("card", "what is hlloween", "halloween"),
]
NEG = [
    "what is a cross", "what is the mass", "what is a crema", "what is a crime",
    "what is a mask", "what is music", "what is a car", "what is a story",
    "what is a gift", "what is snow", "what is a tree", "what is a hen",
    "what is heaven", "what is hollow", "what is a castle", "what is a horse",
    "what is a cat", "what is a pumpkin", "tell me about school",
    "what is a christmas tree", "play a christmas song later",
    "play craz mas music", "read a story about a crime",
]


def run(phrase):
    dialogue = HolidayDialogue(CARD, holiday="christmas")
    return dialogue.route(phrase, input_mode="asr_final")


def main():
    rows = []
    failures = []
    for _, phrase, expected in POS:
        result = run(phrase)
        decision = result.get("decision") or ""
        ok = decision.startswith(expected + ".meaning")
        row = {"kind": "pos", "phrase": phrase, "expected": expected, "decision": decision,
               "repaired": bool(result.get("holiday_word_repaired")), "ok": ok}
        rows.append(row)
        if not ok:
            failures.append(row)
    for phrase in NEG:
        result = run(phrase)
        decision = result.get("decision") or ""
        ok = not (decision.startswith("christmas.meaning") or decision.startswith("halloween.meaning"))
        row = {"kind": "neg", "phrase": phrase, "decision": decision,
               "repaired": bool(result.get("holiday_word_repaired")), "ok": ok}
        rows.append(row)
        if not ok:
            failures.append(row)
    for row in rows:
        print(f"  {'OK ' if row['ok'] else 'FAIL'} {row['kind']} {row['phrase']:32s} -> {row['decision']} repaired={row['repaired']}")
    target = pathlib.Path(__file__).resolve().parents[1] / "eval/result.json"
    target.write_text(json.dumps({"rows": rows, "failures": failures,
                                  "positives": sum(1 for r in rows if r["kind"] == "pos"),
                                  "negatives": sum(1 for r in rows if r["kind"] == "neg"),
                                  "passed": sum(1 for r in rows if r["ok"])}, ensure_ascii=False, indent=1), encoding="utf8")
    print(f"passed {sum(1 for r in rows if r['ok'])}/{len(rows)}; failures {len(failures)}")
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()
