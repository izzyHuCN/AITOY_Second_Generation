#!/usr/bin/env python3
"""Generate the 025 verifier from the frozen 024 verifier."""
from pathlib import Path

BASE = Path(r"C:\AITOY_NEW\Second_Generation")
SRC = BASE / "transition-20261120/en-match-024/verification-tools/verify_runtime_024.py"
DST = BASE / "transition-20261121/en-a1-025/verification-tools/verify_runtime_025.py"

BLOCK = """        # EN-A1-025: basic conversation must not be treated as unclear, and
        # the grammar bounds must stay finite.  These checks are additive to the
        # 024 route matrix; they do not replace any earlier assertion.
        for raw in ('hiya', 'heya', 'ello', 'allo', 'howdy',
                    'hello', 'helo', 'hallo', 'hulo', 'kalo', 'helo buddy'):
            dialogue.clear(); decision = dialogue.route(raw, 0, input_mode='asr_final')
            require(decision.get('action') == 'speak' and
                    decision.get('decision') in ('social.greeting', 'identity.hello'),
                    'A1 greeting did not reach a social reply: ' + raw)
            routes += 1
        for raw, expected in (('i love you', 'social.greeting'),
                              ('i like you', 'social.greeting'),
                              ('do you love me', 'social.greeting'),
                              ('can you sing', 'social.greeting'),
                              ('what can you do', 'social.capabilities'),
                              ('thank you', 'identity.thanks'),
                              ('thanks', 'identity.thanks'),
                              ('thank you buddy', 'identity.thanks')):
            dialogue.clear(); decision = dialogue.route(raw, 0, input_mode='asr_final')
            require(decision.get('action') == 'speak' and
                    decision.get('decision') == expected,
                    'A1 conversation reply differs: ' + raw)
            routes += 1
        for raw in ('w christmas', 'wat christmas', 'wot christmas',
                    'what is hllowing'):
            dialogue.clear(); decision = dialogue.route(raw, 0, input_mode='asr_final')
            require(decision.get('holiday_word_repaired') is True and
                    (decision.get('decision') or '').startswith(('christmas.', 'halloween.')),
                    'A1 damaged holiday word did not repair: ' + raw)
            routes += 1
        for raw in ('story one hundred', 'story one thousand'):
            dialogue.clear(); decision = dialogue.route(raw, 0, input_mode='asr_final')
            require(decision.get('decision') == 'media.number_out_of_range',
                    'A1 number range did not reject beyond the catalog: ' + raw)
            routes += 1
        for raw in ('good night', 'goodnight', 'night night', 'good nite'):
            dialogue.clear(); decision = dialogue.route(raw, 0, input_mode='asr_final')
            require(decision.get('action') == 'goodbye' and
                    decision.get('goodnight') is True,
                    'A1 good night did not mark the dedicated close: ' + raw)
            routes += 1
        for raw in ('goodbye', 'bye', 'see you', 'go to sleep'):
            dialogue.clear(); decision = dialogue.route(raw, 0, input_mode='asr_final')
            require(decision.get('action') == 'goodbye' and
                    not decision.get('goodnight'),
                    'A1 ordinary farewell became good night: ' + raw)
            routes += 1
        runtime_text = (ROOT / 'english/holiday_runtime.py').read_text(encoding='utf8')
        require('_goodnight_notice' in runtime_text and
                "decision.get('goodnight')" in runtime_text and
                "text='Good night! Sleep well.'" in runtime_text,
                'A1 dedicated good night runtime path missing')
        require('good night! sleep well.' in runtime_text.lower(),
                'A1 good night notice text missing')
        report['en_a1_025_basic_conversation'] = True
        report['en_a1_025_grammar_bounds'] = True
        report['en_a1_025_goodnight'] = True
"""

text = SRC.read_text(encoding="utf8")
text = text.replace("EN-MATCH-024", "EN-A1-025")
text = text.replace("FROZEN_RUNTIME_024.json", "FROZEN_RUNTIME_025.json")
anchor = "        report['en_match_024_cleanup_baseline'] = True"
if anchor not in text:
    raise SystemExit("025 flag anchor missing")
text = text.replace(anchor, BLOCK + anchor)
DST.write_text(text, encoding="utf8")
print("written", DST)
for line in text.splitlines():
    if "EN-A1-025" in line or "FROZEN_RUNTIME_025" in line or "en_a1_025" in line:
        print(line.strip())
