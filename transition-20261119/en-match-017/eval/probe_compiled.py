import sys,os
ROOT=r"C:\AITOY_NEW\Second_Generation"
CARD=os.path.join(ROOT,"production_library","user-test-011")
CAP=os.path.join(ROOT,"english","output","asr-captures","89373eaf03bc4c03b85b675aa6999177")
sys.path.insert(0,os.path.join(ROOT,"english"))
from holiday_dialogue import HolidayDialogue,request_frame
from engines import Engines,read_wav
from router import normalize
from media_names import score_title
import hotword_spot as H
eng=Engines(profile="compiled_e12_v1")
d=HolidayDialogue(card_root=CARD,holiday="christmas")
for name in sorted(f for f in os.listdir(CAP) if f.endswith(".wav")):
    key=name.split("_")[1]
    text,_=eng.asr(read_wav(os.path.join(CAP,name)))
    n=normalize(text);core=request_frame(n)[0]
    g=eng.score_phrase(H._phrase(n));frames=max(1,g[2]+1)
    print("==",key,repr(text),"frames",frames)
    numbered=H.number_frame(n);title=H.request(core)
    if numbered and not title:
        kind,head=numbered;rows=[]
        for i,ident in enumerate(d.media_order[kind],1):
            ph=H._phrase(head+" "+H.number_word(i));s=eng.score_phrase(ph)
            if s:rows.append((s[0],ident,ph))
        rows.sort(reverse=True)
        want={"0001":"S001","0002":"S001","0005":"M081","0006":"M081"}.get(key)
        rank=next((i for i,r in enumerate(rows,1) if r[1]==want),None) if want else None
        pf=rows[0][0]/frames;mg=(rows[0][0]-rows[1][0])/frames
        print("   number top",rows[:3],"want",want,"rank",rank,"pf",round(pf,3),"margin",round(mg,3))
    elif title:
        kh,body=title;pre=H._prefix(n);rows=[]
        for e in d.media_names.entries:
            if kh!="any" and e["kind"]!=kh:continue
            s=eng.score_phrase(H._phrase(pre+e["call_name"]))
            if not s:continue
            ts=max(score_title(body,a,False) for a in e["aliases"])
            rows.append((s[0],e["kind"],e["id"],e["call_name"],round(ts,3),s[1],s[2]))
        rows.sort(reverse=True)
        print("   title top",[(round(r[0]/frames,3),r[1],r[2],r[3],r[4]) for r in rows[:6]])
        print("   margin top1-2",round((rows[0][0]-rows[1][0])/frames,3))
    else:
        print("   no frame")
eng.close()
