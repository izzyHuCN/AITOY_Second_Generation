import difflib, sys
sys.path.insert(0, r"C:\AITOY_NEW\Second_Generation\english")
from media_names import _phon_key

def phon(s):
    return "".join(_phon_key(w) for w in s.split())

print("keys:", {w: _phon_key(w) for w in ["christmas","halloween","craz","mas","mass","cremas","crisms","cross","crema","crime","mask","music","hollow","hallowen"]})
POS = ["what is craz mas","what is cremas","wadees cresmas","wat is crez mass","w is craz mass",
       "wot cras mas","what is craz mass","what is crisms","what is crismas","why do people celebrate craz mas",
       "tell me about craz mas","what does craz mas mean","what is holloween","what is hallowen","what is helloween"]
NEG = ["what is a cross","what is the mass","what is a crema","what is a crime","what is a mask","what is music",
       "what is a hen","what is heaven","what is hollow","what is a castle","what is a horse","what is a cat",
       "what is a car","what is a story","what is a gift","what is santa","what is snow","what is a tree"]
for s in POS + NEG:
    tail2 = s.split()[-2:] if len(s.split())>=2 else s.split()
    for size in (2,1):
        tail = " ".join(s.split()[-size:])
        lit = difflib.SequenceMatcher(None, tail, "christmas").ratio()
        ph = difflib.SequenceMatcher(None, phon(tail), "khrstms").ratio() if phon("christmas")=="khrstms" else None
        print(f"{s:35s} tail[{size}]={tail:18s} key={phon(tail):8s} lit={lit:.2f} ph={ph if ph is None else round(ph,2)}")
