import difflib, re, sys
sys.path.insert(0, r"C:\AITOY_NEW\Second_Generation\english")
from media_names import _phon_key

def phon(s):
    return "".join(_phon_key(w) for w in s.split())

def score(tail, h):
    return max(difflib.SequenceMatcher(None, tail, h).ratio(),
               difflib.SequenceMatcher(None, phon(tail), phon(h)).ratio())

POS = ["what is craz mas","what is cremas","wadees cresmas","wat is crez mass","w is craz mass",
       "wot cras mas","what is craz mass","what is christmas","what is crisms","what is crismas",
       "why do people celebrate craz mas","tell me about craz mas","what does craz mas mean"]
NEG = ["what is a story","what is the mass","what is a car","what is this","what is that","what is a gift",
       "what is santa","what is snow","what is a tree","tell me about school","what is music",
       "what does it mean","what is a pumpkin","play a game with me","please play soccer with me",
       "what is a halloween","what is a horse","what is a mask","what is the matter","what is a christmas tree",
       "why do people celebrate holidays","what is a crema","what is a crime","what is a cross",
       "tell me about the story","what is a ham","what is a cat","what is a castle","what is a moss"]
for h in ("christmas","halloween"):
    print("==", h)
    for s in POS:
        w = s.split()
        best = max(score(" ".join(w[i:]), h) for i in range(max(0, len(w)-3), len(w)))
        print(f"  {s:45s} {best:.2f}")
    print("  -- negatives --")
    for s in NEG:
        w = s.split()
        best = max(score(" ".join(w[i:]), h) for i in range(max(0, len(w)-3), len(w)))
        print(f"  {s:45s} {best:.2f}")
