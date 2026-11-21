"""Read-only calibration: can host_score_phrase rank the intended title on real captures?"""
import ctypes as C, json, sys
from pathlib import Path
import numpy as np

ROOT = Path(r"C:\AITOY_NEW\Second_Generation")
sys.path.insert(0, str(ROOT / "english"))
from engines import Engines, read_wav
from holiday_dialogue import HolidayDialogue

CARD = ROOT / "production_library/user-test-011"
CAPS = ROOT / "english/output/asr-captures/89373eaf03bc4c03b85b675aa6999177"
RESULT = ROOT / "transition-20261117/en-asr-013/decoder-research/full-phrase-experiment-001/RESULT.json"

rows = [r for r in json.loads(RESULT.read_text(encoding="utf8"))["results"] if r["kind"] == "historical_user"]
dialogue = HolidayDialogue(CARD)
names = dialogue.media_names
phrases = [(f"{e['kind']}:{e['id']}", e["call_name"]) for e in names.entries]
print(f"candidates={len(phrases)}")

engine = Engines(profile="compiled_e12_v1")
def score(text):
    box = (C.c_double * 3)()
    rc = engine.dll.host_score_phrase(text.encode("ascii"), box)
    if rc:
        return None
    return box[0], int(box[1]), int(box[2]), box[0] / max(1, int(box[2]) - int(box[1]) + 1)

out = []
for row in rows:
    path = CAPS / row["input"]
    if not path.is_file():
        print("missing", row["input"]); continue
    pcm = read_wav(path)
    raw, meta = engine.asr(pcm)
    scored = []
    for identity, call in phrases:
        s = score(call)
        if s: scored.append((identity, call, *s))
    scored.sort(key=lambda r: r[3] / max(1, r[4] - r[3] + 1) if False else r[5], reverse=True)
    expected = row.get("expected_identity")
    rank = next((i + 1 for i, r in enumerate(scored) if r[0] == expected), None)
    raw_s = score(raw)
    top = scored[:3]
    out.append(dict(file=row["input"], reference=row.get("user_confirmed_reference"), expected=expected,
                    raw=raw, rank_by_per_frame=rank, greedy=raw_s,
                    top=[dict(identity=r[0], call=r[1], score=round(r[2], 2), frames=[r[3], r[4]], per_frame=round(r[5], 3)) for r in top]))
    print(f"{row['input']:34s} raw={raw!r:34s} expected={expected} rank={rank} "
          f"top1={top[0][0]} per_frame={top[0][5]:.3f} expected_pf={next((round(r[5],3) for r in scored if r[0]==expected), None)}")

(Path(__file__).parent / "spot_rank.json").write_text(json.dumps(out, indent=1), encoding="utf8")
engine.close()
