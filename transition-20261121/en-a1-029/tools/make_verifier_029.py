#!/usr/bin/env python3
"""Generate the 029 verifier from the 028 verifier and add EN-A1-029 checks."""
from pathlib import Path

BASE = Path(r"C:\AITOY_NEW\Second_Generation")
SRC = BASE / "transition-20261121/en-a1-028/verification-tools/verify_runtime_028.py"
DST = BASE / "transition-20261121/en-a1-029/verification-tools/verify_runtime_029.py"

BLOCK = '''        # EN-A1-029: the independent 2026-11-24 probe is the contract.  Ordinary
        # sentences must stay inert, and the observed short forms must dispatch.
        for raw in ('stock', 'continue the song is the name of a chapter',
                    'resume the music later', 'resumed yesterday',
                    'goodbye is only a word', 'see you tomorrow in the story',
                    'I said bye bye', 'ba ba', 'contain', 'country', 'can you'):
            require(command_from_text(raw) is None, 'A1-029 accepted a non-command: ' + raw)
        for raw in ('stopck', 'stop'):
            require(command_from_text(raw) == 'Stop', 'A1-029 Stop form missed: ' + raw)
        for raw in ('contiu', 'contenu', 'ctiiu', 'continue'):
            require(command_from_text(raw) == 'Continue', 'A1-029 Continue form missed: ' + raw)
        for raw in ('by bye', 'bybye', 'good by', 'bye bye'):
            require(command_from_text(raw) == 'Goodbye', 'A1-029 Goodbye form missed: ' + raw)
        require('stock' not in ('stopck',), 'A1-029 must not treat stock as Stop')
        # Two near frames captured 20 ms apart must receive different playback
        # references; the old newest-tail snapshot paired both with marker 4.
        pair_sink = DeviceSink()
        for marker in range(1, 5):
            pair_sink.reference_blocks.append(
                (marker * 0.02, np.full(480, marker, dtype='<i2').tobytes()))
        pair_monitor = BargeInMonitor(pair_sink, None, None)
        pair_seen = []
        class PairEcho:
            def cancel_echo(self, near, far):
                pair_seen.append((near[0], far[0]))
                return near
        pair_monitor.aec = PairEcho()
        for capture in (0.031, 0.052):
            pair_monitor._cancel_echo(np.full(320, capture * 1000, dtype=np.int16), capture)
        require(len(pair_seen) == 2 and pair_seen[0][1] != pair_seen[1][1],
                'A1-029 AEC reference did not follow capture time: ' + repr(pair_seen))
        require(pair_seen[0][1] == 1 and pair_seen[1][1] == 2,
                'A1-029 AEC reference selected the wrong blocks: ' + repr(pair_seen))
        require(bargein_text.count('reference_snapshot_at') >= 1 and
                'reference_snapshot_at' in audio_text,
                'A1-029 capture-time reference hook missing')
        # Only a story reply may start a voice monitor; a confirmation or
        # fallback reply must not open the microphone after its prompt.
        reply_block = runtime_text[runtime_text.index("monitor_playback=decision['action']=='story'"):
                                   runtime_text.index("def close(self):")]
        require("if monitor_playback:self._start_bargein(g)" in reply_block,
                'A1-029 story monitor is not conditional')
        require("if monitor_playback:self._stop_bargein()" in reply_block,
                'A1-029 story monitor stop is not conditional')
        require('_start_bargein(g)' not in reply_block.replace("if monitor_playback:self._start_bargein(g)", ''),
                'A1-029 non-story reply still starts a monitor')
        # The queue carries the capture timestamp, not only raw PCM.
        class QueueSink:
            def reference_snapshot(self, seconds=.6): return np.zeros(0, np.int16)
        queue_monitor = BargeInMonitor(QueueSink(), None, None)
        queue_monitor._input(np.zeros(320, dtype=np.int16).tobytes(), 320, None, None)
        payload = queue_monitor.queue.get_nowait()
        require(isinstance(payload, bytes) and hasattr(payload, 'captured_at'),
                'A1-029 microphone block lost its capture time')
        report['en_a1_029_command_exact'] = True
        report['en_a1_029_aec_capture_pairing'] = True
        report['en_a1_029_story_only_monitor'] = True
'''

text = SRC.read_text(encoding="utf8")
for old, new in (
    ("FROZEN_RUNTIME_028.json", "FROZEN_RUNTIME_029.json"),
    ("'release': 'EN-A1-028'", "'release': 'EN-A1-029'"),
    ("frozen.get('release') == 'EN-A1-028'", "frozen.get('release') == 'EN-A1-029'"),
    ("EN-A1-028 尚未冻结。", "EN-A1-029 尚未冻结。"),
):
    if old not in text:
        raise SystemExit("029 replacement missing: " + old)
    text = text.replace(old, new)
if "bargein_text = " not in text:
    anchor = "        from bargein import command_from_text, BargeInMonitor\n"
    if anchor not in text:
        raise SystemExit("029 bargein import anchor missing")
    text = text.replace(anchor, anchor + "        bargein_text = (ROOT / 'english/bargein.py').read_text(encoding='utf8')\n        audio_text = (ROOT / 'english/holiday_audio.py').read_text(encoding='utf8')\n")
anchor2 = "        report['en_a1_028_command_atomicity'] = True\n"
if anchor2 not in text:
    raise SystemExit("029 insertion anchor missing")
text = text.replace(anchor2, anchor2 + "\n" + BLOCK)
DST.write_text(text, encoding="utf8")
print("written", DST)
