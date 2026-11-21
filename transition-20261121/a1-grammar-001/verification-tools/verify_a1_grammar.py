"""Read-only A1 grammar checks; no camera, microphone, serial port or flash."""
from pathlib import Path
import argparse, copy, json, sys, traceback

BASE = Path(__file__).resolve().parents[3]
PATCHED = Path(__file__).resolve().parents[1] / 'work' / 'new' / 'english'
CARD = BASE / 'production_library' / 'user-test-011'
sys.path.insert(0, str(PATCHED))
sys.path.insert(1, str(BASE / 'english'))

import holiday_dialogue, hotword_spot, media_names
from holiday_dialogue import HolidayDialogue


def expect(condition, message):
    if not condition:
        raise AssertionError(message)


class DummyMedia:
    def __init__(self):
        self.entries = []
        self.by_id = {}
        for index in range(1, 1001):
            entry = {'kind': 'story', 'id': 'S%04d' % index,
                     'call_name': 'story number %d' % index,
                     'aliases': ['story number one']}
            self.entries.append(entry)
            self.by_id[('story', entry['id'])] = entry


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    checks = []

    def check(name, condition, detail=''):
        checks.append({'name': name, 'passed': bool(condition), 'detail': detail})
        expect(condition, name + ': ' + detail)

    check('patched_module_loaded', holiday_dialogue.__file__.startswith(str(PATCHED)),
          holiday_dialogue.__file__)
    for number, expected in ((1, 'one'), (99, 'ninety nine'), (100, 'one hundred'),
                             (101, 'one hundred one'), (240, 'two hundred forty'),
                             (999, 'nine hundred ninety nine'), (1000, 'one thousand')):
        actual = hotword_spot.number_word(number)
        check('number_word_%d' % number, actual == expected, actual)
    for bad in (0, 1001):
        try:
            hotword_spot.number_word(bad)
        except ValueError:
            passed = True
        else:
            passed = False
        check('number_word_reject_%d' % bad, passed, 'ValueError')
    for text, expected in (('story one thousand', ('story', 1000)),
                           ('track two hundred forty', ('music', 240)),
                           ('story nine hundred ninety nine', ('story', 999)),
                           ('story one hundred and one', ('story', 101))):
        actual = media_names.catalog_number(text)
        check('catalog_' + text.replace(' ', '_'), actual == expected, str(actual))

    dummy = DummyMedia()
    calls = []

    def score_phrase(text):
        calls.append(text)
        return (-1.0, 0, 100)

    result = hotword_spot.propose(dummy, {'story': [], 'music': []},
                                  'play story number one', 'play story number one',
                                  score_phrase, 120)
    check('title_prefilter_bounded', len(calls) <= 49, 'acoustic calls=%d result=%s' % (len(calls), result))

    base = HolidayDialogue(card_root=str(CARD))
    cases = [
        ('hello', 'identity.hello', 'speak'),
        ('helo', 'social.greeting', 'speak'),
        ('hallo', 'social.greeting', 'speak'),
        ('hulo', 'social.greeting', 'speak'),
        ('kalo', 'social.greeting', 'speak'),
        ('hiya', 'social.greeting', 'speak'),
        ('howdy', 'social.greeting', 'speak'),
        ('thank you', 'identity.thanks', 'speak'),
        ('thank you buddy', 'identity.thanks', 'speak'),
        ('what can you do', 'social.capabilities', 'speak'),
        ('i love you', 'social.greeting', 'speak'),
        ('tell me a joke', 'social.greeting', 'speak'),
        ('are you a robot', 'social.greeting', 'speak'),
        ('i am tired', 'social.greeting', 'speak'),
        ('can you sing', 'social.greeting', 'speak'),
        ('good by', 'control.sleep', 'goodbye'),
        ('good night', 'control.sleep', 'goodbye'),
        ('see you', 'control.sleep', 'goodbye'),
        ('bye bye', 'control.sleep', 'goodbye'),
        ('w christmas', 'christmas.meaning.1', 'speak'),
        ('what is christmas', 'christmas.meaning.1', 'speak'),
        ('play christmas music', 'music.holiday_request', 'music'),
        ('track one', 'media.catalog_number', 'music'),
        ('track eighty one', 'media.catalog_number', 'music'),
        ('track aeion', 'fallback.unclear', 'speak'),
        ('track a tin', 'fallback.unclear', 'speak'),
        ('play honta canifuia', 'media.name_confirmation', 'speak'),
        ('play hotel california', 'media.exact', 'music'),
    ]
    for text, decision, action in cases:
        dialogue = copy.deepcopy(base)
        reply = dialogue.route(text, input_mode='asr_final')
        ok = reply.get('decision') == decision and reply.get('action') == action
        check('route_' + text.replace(' ', '_'), ok,
              '%s / %s' % (reply.get('decision'), reply.get('action')))
    dialogue = copy.deepcopy(base)
    reply = dialogue.route('hello tell me a story', input_mode='asr_final')
    check('greeting_does_not_swallow_request',
          reply.get('action') == 'story' and reply.get('decision') != 'social.greeting',
          '%s / %s' % (reply.get('action'), reply.get('decision')))

    report = {'passed': all(item['passed'] for item in checks), 'devices_opened': False,
              'checks': checks, 'patched_root': str(PATCHED)}
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf8')
    print(json.dumps({'passed': report['passed'], 'checks': len(checks)}, ensure_ascii=False))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception:
        traceback.print_exc()
        raise
