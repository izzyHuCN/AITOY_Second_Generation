import sys,os
ROOT=r"C:\AITOY_NEW\Second_Generation"
CARD=os.path.join(ROOT,"production_library","user-test-011")
CAP=os.path.join(ROOT,"english","output","asr-captures","89373eaf03bc4c03b85b675aa6999177")
sys.path.insert(0,os.path.join(ROOT,"english"))
from holiday_dialogue import HolidayDialogue,request_frame
from engines import Engines,read_wav
from router import normalize
import hotword_spot as H
eng=Engines(profile="compiled_e12_v1")
d=HolidayDialogue(card_root=CARD,holiday="christmas")
for name,key in [("utterance_0001_generation_1.wav","0001"),("utterance_0011_generation_8.wav","0011")]:
    text,_=eng.asr(read_wav(os.path.join(CAP,name)))
    n=normalize(text); core=request_frame(n)[0]
    g=eng.score_phrase(H._phrase(n))
    print("==",key,repr(text),"core",repr(core),"greedy",g,"frames",max(1,g[2]+1))
    print(" number_frame",H.number_frame(n),"request",H.request(core))
    found=H.propose(d.media_names,d.media_order,n,core,eng.score_phrase)
    print(" propose",found)
    if found is None:
        # manual ranking dump for the relevant branch
        numbered=H.number_frame(n)
        if numbered:
            kind,head=numbered
            rows=[]
            for i,ident in enumerate(d.media_order[kind],1):
                ph=H._phrase(head+" "+H.number_word(i)); s=eng.score_phrase(ph)
                if s: rows.append((s[0],ident,ph,s[1],s[2]))
            rows.sort(reverse=True)
            for r in rows[:5]:print("   cand",r)
            best=rows[0][0];other=rows[1][0]
            print("   pf",best/max(1,g[2]+1),"margin",(best-other)/max(1,g[2]+1))
        else:
            kind_hint,body=H.request(core)
            ranked=[]
            for e in d.media_names.entries:
                ts=max(H.score_title(body,a,False) for a in e["aliases"])
                if ts>=.4:ranked.append((round(ts,3),e["id"],e["call_name"]))
            ranked.sort(reverse=True)
            print("   text top",ranked[:8])
eng.close()
