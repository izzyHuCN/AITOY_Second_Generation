#!/usr/bin/env python3
"""Generate the 027 verifier from the frozen 026 verifier."""
from pathlib import Path

BASE = Path(r"C:\AITOY_NEW\Second_Generation")
SRC = BASE / "transition-20261121/en-a1-026/verification-tools/verify_runtime_026.py"
DST = BASE / "transition-20261121/en-a1-027/verification-tools/verify_runtime_027.py"

BLOCK = """        # EN-A1-027 / A1b: a damaged holiday word inside a story request must be
        # repaired and confirmed, while short/near-miss words stay unclear.
        for raw in ('tell me a chrestmas story', 'tell me a creasm my story'):
            dialogue.clear(); dialogue.used.clear(); decision = dialogue.route(raw, 0, input_mode='asr_final')
            require(decision.get('decision') == 'stories.asr_confirmation' and
                    decision.get('proposed_holiday') == 'christmas',
                    'A1b damaged story request did not ask for confirmation: ' + raw)
            routes += 1
            decision = dialogue.route('yes', 1, input_mode='asr_final')
            require(decision.get('action') == 'story' and decision.get('state', {}).get('holiday') == 'christmas',
                    'A1b story confirmation did not select the proposed holiday: ' + raw)
            routes += 1
        dialogue.clear(); decision = dialogue.route('what is the cresmas', 0, input_mode='asr_final')
        require(decision.get('decision') == 'christmas.meaning.1' and decision.get('holiday_word_repaired') is True,
                'A1b full-sentence holiday repair differs')
        routes += 1
        for raw in ('tell me a crema story', 'tell me a crime story', 'tell me a cross story'):
            dialogue.clear(); decision = dialogue.route(raw, 0, input_mode='asr_final')
            require(decision.get('decision') != 'stories.asr_confirmation' and
                    decision.get('holiday_word_repaired') is not True,
                    'A1b repair swallowed a short near-miss: ' + raw)
            routes += 1
        # EN-A1-027 / PC barge-in: closed commands only; the device prompt is not a command.
        from bargein import command_from_text, BargeInMonitor
        from holiday_audio import DeviceSink
        for raw in ('stop', 'stop it', 'stop now', 'please stop', 'stop the music', 'pause'):
            require(command_from_text(raw) == 'Stop', 'Barge-in Stop mismatch: ' + raw)
        for raw in ('continue', 'continue playing', 'continue the story', 'please continue', 'resume', 'go on'):
            require(command_from_text(raw) == 'Continue', 'Barge-in Continue mismatch: ' + raw)
        for raw in ('bye bye', 'goodbye', 'see you', 'good night'):
            require(command_from_text(raw) == 'Goodbye', 'Barge-in Goodbye mismatch: ' + raw)
        for raw in ('I am listening.', 'stop the music please', 'hello', 'hello there'):
            require(command_from_text(raw) is None, 'Barge-in accepted an open-ended phrase: ' + raw)
        class StubStream:
            def __init__(self):
                self.active = False
                self.latency = .02
                self.time = 0
            def start(self): self.active = True
            def abort(self): self.active = False
            def stop(self): self.active = False
            def close(self): self.active = False
        sink = DeviceSink(None)
        sink.stream = StubStream()
        sink.data = memoryview(np.zeros(960, dtype=np.int16)).cast('B')
        sink.position = 100
        sink.pause()
        require(sink.paused.is_set() and sink.data is not None and sink.position == 100,
                'Pause did not preserve the current PCM position')
        sink.resume()
        require(not sink.paused.is_set(), 'Resume did not clear the pause')
        sink.flush()
        class FakeSink:
            def reference_snapshot(self, seconds=.6): return np.zeros(0, np.int16)
        class FakeEngine:
            def asr(self, pcm): return 'stop', {'asr_ms': 1}
        events = []
        monitor = BargeInMonitor(FakeSink(), FakeEngine(), lambda command, text: events.append((command, text)), threshold=450)
        for _ in range(4): monitor._process(np.full(320, 100, dtype=np.int16))
        for _ in range(5): monitor._process(np.full(320, 1200, dtype=np.int16))
        for _ in range(16): monitor._process(np.full(320, 50, dtype=np.int16))
        require(events == [('Stop', 'stop')], 'Barge-in monitor did not dispatch the decoded command')
        runtime_text = (ROOT / 'english/holiday_runtime.py').read_text(encoding='utf8')
        for needle in ('_voice_command', '_voice_close', '_start_bargein', 'self.sink.pause()',
                       'self.sink.resume()', "voice_closed", 'spoken_goodbye=False',
                       '_stop_bargein()'):
            require(needle in runtime_text, 'Barge-in runtime wiring missing: ' + needle)
        app_text = (ROOT / 'english/holiday_app.py').read_text(encoding='utf8')
        require('stop / continue / bye bye' in app_text, 'PC demo does not tell the user the voice command set')
        report['en_a1_027_a1b_repair'] = True
        report['en_a1_027_bargein'] = True
"""

text = SRC.read_text(encoding="utf8")
text = text.replace("FROZEN_RUNTIME_026.json", "FROZEN_RUNTIME_027.json")
text = text.replace("'release': 'EN-A1-026'", "'release': 'EN-A1-027'")
text = text.replace("frozen.get('release') == 'EN-A1-026'", "frozen.get('release') == 'EN-A1-027'")
text = text.replace("EN-A1-026 尚未冻结。", "EN-A1-027 尚未冻结。")
anchor = "        report['en_a1_026_hello_variants'] = True"
if anchor not in text:
    raise SystemExit("027 anchor missing")
text = text.replace(anchor, anchor + "\n" + BLOCK)
DST.write_text(text, encoding="utf8")
print("written", DST)
