"""Independent contract probes. No microphone, playback, source edits or acceptance claims."""
import importlib.util
import json
from pathlib import Path
import sys
from review_paths import output_dir

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / 'independent-controls.json'


def main():
    target = output_dir(OUT.parent) / OUT.name
    path = ROOT / 'english/holiday_controls.py'
    spec = importlib.util.spec_from_file_location('reviewed_controls', path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    checks = []

    def check(name, condition, actual=None):
        checks.append({'name': name, 'pass': bool(condition), 'actual': actual})

    for button in ('Music', 'Talk'):
        for duration in (0, 10, 29, 30, 80, 999, 1000, 1001, 5000):
            b = module.ButtonDebouncer()
            check(f'{button}_{duration}_press_no_action', b.press(button, 300) == [])
            events = b.release(button, 300 + duration)
            expected = [] if duration < 30 else [button + ('Long' if duration >= 1000 else 'Short')]
            check(f'{button}_{duration}_release', events == expected, events)
        b = module.ButtonDebouncer()
        b.press(button, 0)
        check(f'{button}_long_threshold_not_early', b.poll(999) == [])
        check(f'{button}_long_threshold', b.poll(1000) == [button + 'Long'])
        check(f'{button}_no_repeat_poll', b.poll(2000) == [])
        check(f'{button}_release_after_long_no_short', b.release(button, 3000) == [])
        b = module.ButtonDebouncer()
        b.press(button, 0)
        b.press(button, 800)
        check(f'{button}_repeated_keydown_does_not_delay_long', b.poll(1000) == [button + 'Long'])

    c = module.Controller()
    check('talk_short_disabled_is_noop', c.handle('TalkShort') == [] and c.snapshot()['mode'] == 'idle')
    c.handle('MusicShort')
    before = c.snapshot()
    check('music_owns_audio', before['mode'] == 'music' and not before['talk'])
    c.handle('TalkLong')
    snap = c.snapshot()
    check('talk_cancels_music', snap['talk'] and snap['mode'] == 'listening' and snap['generation'] > before['generation'])
    c.context['pending_choice'] = ['x', 'y']
    g = c.snapshot()['generation']
    c.silence_timeout()
    snap = c.snapshot()
    check('silence_keeps_talk_enabled', snap['talk'] and snap['mode'] == 'listening', snap)
    check('silence_clears_choice', not snap['context'])
    check('silence_does_not_cancel_generation', snap['generation'] == g)
    check('music_long_during_talk_is_noop', c.handle('MusicLong') == [] and c.snapshot()['talk'])
    c.handle('TalkShort')
    check('short_submits_recording', c.snapshot()['mode'] == 'processing')
    c.mode = 'speaking'
    previous = c.snapshot()['generation']
    effects = c.handle('TalkShort')
    check('short_during_speech_cancels', c.snapshot()['mode'] == 'listening' and c.snapshot()['talk'] and c.snapshot()['generation'] > previous, effects)
    check('stale_generation_rejected', not c.accept(previous))
    check('new_generation_accepted', c.accept(c.snapshot()['generation']))
    c.handle('MusicShort')
    snap = c.snapshot()
    check('latest_music_request_exits_talk', snap['mode'] == 'music' and not snap['talk'])
    c.handle('MusicLong')
    check('music_long_stops', c.snapshot()['mode'] == 'idle')
    c.handle('TalkLong')
    c.handle('TalkLong')
    check('talk_off_does_not_resume_music', c.snapshot()['mode'] == 'idle' and not c.snapshot()['talk'])
    c.handle('TalkLong')
    c.handle('Stop')
    check('stop_keeps_talk', c.snapshot()['talk'] and c.snapshot()['mode'] == 'listening')
    c.handle('Goodbye')
    check('goodbye_turns_talk_off', not c.snapshot()['talk'] and c.snapshot()['mode'] == 'idle')
    report = {'kind': 'independent_static_contract_execution', 'checks': checks,
              'passed': sum(x['pass'] for x in checks), 'total': len(checks),
              'microphone_opened': False, 'actual_audio_played': False,
              'child_experience_accepted': False, 'S3_accepted': False}
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'checks'}, ensure_ascii=False))
    return 0 if all(x['pass'] for x in checks) else 1


if __name__ == '__main__':
    raise SystemExit(main())
