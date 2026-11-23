#!/usr/bin/env python3
"""Generate the 028 verifier from the 027 verifier and add EN-A1-028 checks."""
from pathlib import Path

BASE = Path(r"C:\AITOY_NEW\Second_Generation")
SRC = BASE / "transition-20261121/en-a1-027/verification-tools/verify_runtime_027.py"
DST = BASE / "transition-20261121/en-a1-028/verification-tools/verify_runtime_028.py"

BLOCK = """        # EN-A1-028: finite command forms observed on the 2026-11-23 real run.
        # The allow-list is intentionally closed; near-miss words must stay inert.
        for raw in ('containu', 'contanu', 'contain you', 'cantanio', 'canu',
                    'comiu', 'conani', 'canio', 'continue please'):
            require(command_from_text(raw) == 'Continue', 'A1-028 Continue variant missed: ' + raw)
        for raw in ('b bay', 'ba bay', 'to bye', 'good by', 'goodby'):
            require(command_from_text(raw) == 'Goodbye', 'A1-028 Goodbye variant missed: ' + raw)
        for raw in ('contain', 'country', 'can you', 'stop the music please',
                    'I am listening.', 'hello there'):
            require(command_from_text(raw) is None, 'A1-028 accepted an open-ended phrase: ' + raw)
        # Stories opened by voice or holiday confirmation must start the same
        # barge-in monitor as catalog stories, around the whole playback wait.
        story_block = runtime_text[runtime_text.index("if not decision['segments']:continue"):
                                   runtime_text.index("def close(self):")]
        require('_start_bargein(g)' in story_block and '_wait_pipeline(g)' in story_block and
                story_block.index('_start_bargein(g)') < story_block.index('_wait_pipeline(g)'),
                'A1-028 voice story path does not start barge-in around playback')
        require('_stop_bargein()' in story_block,
                'A1-028 voice story path does not stop barge-in')
        # Pause/resume/close must be generation-atomic: no shared sink action may
        # be taken after releasing state_lock and before a new generation can win.
        stop_block = runtime_text[runtime_text.index("if command=='Stop':"):
                                  runtime_text.index("if command=='Continue':")]
        require('with self.state_lock:' in stop_block and
                stop_block.index('with self.state_lock:') < stop_block.index('self.sink.pause()') and
                stop_block.index('self.sink.pause()') < stop_block.index('self.emit('),
                'A1-028 Stop is not atomic with generation check')
        continue_block = runtime_text[runtime_text.index("if command=='Continue':"):
                                      runtime_text.index("if command=='Goodbye':")]
        require('with self.state_lock:' in continue_block and
                continue_block.index('with self.state_lock:') < continue_block.index('self.sink.resume()') and
                continue_block.index('self.sink.resume()') < continue_block.index('self.emit('),
                'A1-028 Continue is not atomic with generation check')
        close_block = runtime_text[runtime_text.index('def _voice_close'):runtime_text.index('def _work')]
        require(close_block.index('with self.state_lock:') < close_block.index('self.pipeline.cancel()') and
                close_block.index('with self.state_lock:') < close_block.index('self.sink.flush()'),
                'A1-028 close does not cancel the shared owner atomically')
        report['en_a1_028_command_variants'] = True
        report['en_a1_028_story_monitor'] = True
        report['en_a1_028_command_atomicity'] = True
"""

text = SRC.read_text(encoding="utf8")
text = text.replace("FROZEN_RUNTIME_027.json", "FROZEN_RUNTIME_028.json")
text = text.replace("'release': 'EN-A1-027'", "'release': 'EN-A1-028'")
text = text.replace("frozen.get('release') == 'EN-A1-027'", "frozen.get('release') == 'EN-A1-028'")
text = text.replace("EN-A1-027 尚未冻结。", "EN-A1-028 尚未冻结。")
anchor = "        report['en_a1_027_bargein'] = True"
if anchor not in text:
    raise SystemExit("028 anchor missing")
text = text.replace(anchor, anchor + "\n" + BLOCK)
DST.write_text(text, encoding="utf8")
print("written", DST)
