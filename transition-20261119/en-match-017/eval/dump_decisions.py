"""Dump current decisions for the historical capture transcripts (read-only)."""
import json, sys
from pathlib import Path
ROOT = Path(r"C:\AITOY_NEW\Second_Generation")
sys.path.insert(0, str(ROOT / "english"))
from holiday_dialogue import HolidayDialogue

CARD = ROOT / "production_library/user-test-011"
RESULT = ROOT / "transition-20261117/en-asr-013/decoder-research/full-phrase-experiment-001/RESULT.json"
rows = [r for r in json.loads(RESULT.read_text(encoding="utf8"))["results"] if r["kind"] == "historical_user"]
for row in rows:
    d = HolidayDialogue(CARD)
    dec = d.route(row["actual_greedy"], input_mode="asr_final")
    proposed = [m["id"] for m in dec.get("proposed_media", [])]
    print(f"{row['input']:34s} ref={row['user_confirmed_reference']:28s} greedy={row['actual_greedy']:28s} "
          f"expected={row['expected_identity']:12s} decision={dec.get('decision')} proposed={proposed}")
