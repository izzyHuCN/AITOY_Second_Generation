#!/usr/bin/env python3
"""Generate the 026 verifier from the frozen 025 verifier."""
from pathlib import Path

BASE = Path(r"C:\AITOY_NEW\Second_Generation")
SRC = BASE / "transition-20261121/en-a1-025/verification-tools/verify_runtime_025.py"
DST = BASE / "transition-20261121/en-a1-026/verification-tools/verify_runtime_026.py"

BLOCK = """        # EN-A1-026: repeated-letter hello spellings are the same social turn.
        # Keep the repair whole-utterance only: a command beginning with hello
        # must not be swallowed by the greeting repair.
        for raw in ('helllo', 'helloo', 'hellllo', 'helllo buddy'):
            dialogue.clear(); decision = dialogue.route(raw, 0, input_mode='asr_final')
            require(decision.get('action') == 'speak' and
                    decision.get('decision') in ('social.greeting', 'identity.hello'),
                    'A1-026 hello variant did not reach a social reply: ' + raw)
            routes += 1
        for raw in ('hello there', 'help', 'hell', 'yellow'):
            dialogue.clear(); decision = dialogue.route(raw, 0, input_mode='asr_final')
            require(decision.get('decision') not in ('social.greeting', 'identity.hello'),
                    'A1-026 hello repair swallowed a non-greeting: ' + raw)
            routes += 1
        report['en_a1_026_hello_variants'] = True
"""

text = SRC.read_text(encoding="utf8")
text = text.replace("FROZEN_RUNTIME_025.json", "FROZEN_RUNTIME_026.json")
text = text.replace("'release': 'EN-A1-025'", "'release': 'EN-A1-026'")
text = text.replace("frozen.get('release') == 'EN-A1-025'", "frozen.get('release') == 'EN-A1-026'")
text = text.replace("EN-A1-025 尚未冻结。", "EN-A1-026 尚未冻结。")
anchor = "        report['en_a1_025_goodnight'] = True"
if anchor not in text:
    raise SystemExit("026 anchor missing")
text = text.replace(anchor, anchor + "\n" + BLOCK)
DST.write_text(text, encoding="utf8")
print("written", DST)
for line in text.splitlines():
    if "EN-A1-026" in line or "FROZEN_RUNTIME_026" in line or "en_a1_026" in line:
        print(line.strip())
