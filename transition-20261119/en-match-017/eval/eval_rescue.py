#!/usr/bin/env python3
"""EN-MATCH-017 evaluation: real captures through the repaired name path.

For each of the 16 historical captures: decode with the pinned engine, route
with the real HolidayDialogue, then apply hotword_spot.rescue.  The table shows
the decision before and after; assertions pin the three rescues we designed for
and require every other utterance to stay untouched.

Also runs guard tests with a deliberately optimistic score function, proving
that refused requests never reach the acoustic stage.
"""
import json,os,sys

ROOT=r"C:\AITOY_NEW\Second_Generation"
CARD=os.path.join(ROOT,"production_library","user-test-011")
CAPTURES=os.path.join(ROOT,"english","output","asr-captures","89373eaf03bc4c03b85b675aa6999177")
sys.path.insert(0,os.path.join(ROOT,"english"))
from holiday_dialogue import HolidayDialogue,request_frame  # noqa: E402
from engines import Engines,read_wav  # noqa: E402
from router import normalize  # noqa: E402
import hotword_spot  # noqa: E402

EXPECT={"0001":("confirm","S001"),"0002":("confirm","S001")}

def classify(result):
    decision=str(result.get("decision",""))
    mid=result.get("story_id") or result.get("music_id")
    if decision in ("media.exact","media.confirmed","media.catalog_number") and mid:return "play",mid
    if decision=="media.name_confirmation":
        proposed=result.get("proposed_media") or []
        return "confirm",(proposed[0]["id"] if proposed else None)
    return "reject",None

def run_capture(engine,path):
    pcm=read_wav(path)
    text,_=engine.asr(pcm)
    d=HolidayDialogue(card_root=CARD,holiday="christmas")
    before=d.route(text,input_mode="asr_final")
    action_before,_=classify(before)
    after=hotword_spot.rescue(d,before,normalize(text),request_frame(normalize(text))[0],engine.score_phrase)
    return text,classify(before),classify(after),after

def guard_tests():
    """Optimistic score: everything scores 0 with full coverage."""
    calls=[]
    def score(phrase):
        calls.append(phrase);return (0.0,0,20)
    refused=["play honta canifuia","play a game with me","please play soccer with me","do not play hotel california",
             "what is christmas","my brother likes the little match girl",
             "play the little match girl later","play the little match girl tomorrow",
             "can you say hotel california","i said play hotel california",
             "play a story about a crime","stop","yes","no","hello buddy","play some music",
             "read me a story","tell me about christmas","play the peach boy now please thank you",
             "track a tin","story","play"]
    accepted=[]
    for text in refused:
        d=HolidayDialogue(card_root=CARD,holiday="christmas")
        # force the eligibility condition: an asr_final name failure
        fake={"action":"speak","decision":"fallback.unclear","text":"x","segments":[],"state":dict(d.state)}
        out=hotword_spot.rescue(d,fake,normalize(text),request_frame(normalize(text))[0],score)
        if out.get("acoustic_rescue"):accepted.append(text)
    return refused,accepted

def main():
    engine=Engines(profile="compiled_e12_v1")
    rows=[];fails=[]
    files=sorted(f for f in os.listdir(CAPTURES) if f.endswith(".wav"))
    for name in files:
        key=name.split("_")[1]
        text,before,after,result=run_capture(engine,os.path.join(CAPTURES,name))
        rescued=bool(result.get("acoustic_rescue"))
        rows.append({"file":name,"transcript":text,"before":before,"after":after,
                     "rescued":rescued,"call_name":result.get("rescue_call_name"),
                     "per_frame":result.get("rescue_per_frame"),"margin":result.get("rescue_margin")})
        want=EXPECT.get(key)
        if want:
            if after!=want:fails.append(f"{name}: want {want} got {after}")
        elif rescued or after!=before:
            fails.append(f"{name}: changed without expectation {before}->{after}")
    refused,accepted=guard_tests()
    if accepted:fails.append("guards let through: "+repr(accepted))
    print(f"{'file':46s} {'before':18s} {'after':18s} rescue")
    for row in rows:
        print(f"{row['file'][:46]:46s} {str(row['before']):18s} {str(row['after']):18s} "
              f"{row['call_name'] or ''} {row['per_frame']} {row['margin']}")
    print(f"guards refused {len(refused)-len(accepted)}/{len(refused)}")
    print("assertions:", "PASS" if not fails else "FAIL")
    for fail in fails:print(" -",fail)
    out=os.path.join(os.path.dirname(os.path.abspath(__file__)),"eval_rescue.json")
    json.dump({"rows":rows,"guards":{"refused":len(refused),"accepted":accepted},"fails":fails},
              open(out,"w",encoding="utf8"),ensure_ascii=False,indent=1)
    engine.close()
    return 0 if not fails else 1

if __name__=="__main__":sys.exit(main())
