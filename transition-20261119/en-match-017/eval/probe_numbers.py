"""Calibrate host_score_phrase on spelled catalog numbers (read-only)."""
import ctypes as C, sys
from pathlib import Path
ROOT = Path(r"C:\AITOY_NEW\Second_Generation")
sys.path.insert(0, str(ROOT / "english"))
from engines import Engines, read_wav
from holiday_dialogue import HolidayDialogue
from media_names import CARDINALS, TENS

CARD = ROOT / "production_library/user-test-011"
CAPS = ROOT / "english/output/asr-captures/89373eaf03bc4c03b85b675aa6999177"
CASES = [("utterance_0001_generation_1.wav", "story", 1),
         ("utterance_0002_generation_1.wav", "story", 1),
         ("utterance_0005_generation_6.wav", "music", 81),
         ("utterance_0006_generation_6.wav", "music", 81),
         ("utterance_0007_generation_6.wav", "music", 81)]

def word(n):
    if n < 20:
        return CARDINALS[n]
    tens, one = divmod(n, 10)
    base = TENS[tens * 10]
    return base if one == 0 else base + " " + CARDINALS[one]

dialogue = HolidayDialogue(CARD)
engine = Engines(profile="compiled_e12_v1")
def score(text):
    box = (C.c_double * 3)()
    rc = engine.dll.host_score_phrase(text.encode("ascii"), box)
    return None if rc else (box[0], int(box[1]), int(box[2]))
for name, kind, expected in CASES:
    pcm = read_wav(CAPS / name)
    raw, meta = engine.asr(pcm)
    T = int(meta["output_frames"])
    greedy = score(raw)
    head = "story" if kind == "story" else "track"
    rows = []
    for n in range(1, 82):
        s = score(head + " " + word(n))
        if s: rows.append((n, *s))
    rows.sort(key=lambda r: r[1], reverse=True)
    rank = next(i + 1 for i, r in enumerate(rows) if r[0] == expected)
    exp = next(r for r in rows if r[0] == expected)
    second = rows[1] if rows[0][0] == expected else rows[0]
    print(f"\n{name} raw={raw!r} T={T} greedy={greedy}")
    for n, sc, st, en in rows[:5]:
        print(f"   {head} {word(n):14s} score={sc:9.2f} pf={sc/T:7.3f} span={st}-{en} {'<==' if n == expected else ''}")
    print(f"   expected={expected} rank={rank} pf={exp[1]/T:.3f} top_pf={rows[0][1]/T:.3f} "
          f"margin_pf={(exp[1]-rows[0][1])/T if rank>1 else (exp[1]-second[1])/T:.3f}")
engine.close()
