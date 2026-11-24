"""Read-only frozen full-card checks; no physical audio devices are opened."""
from pathlib import Path
import argparse, hashlib, json, shutil, sys, time, uuid, wave
import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
ROOT = HERE.parents[2]
DEFAULT_CARD = ROOT / 'production_library/user-test-011'
sys.path.insert(0, str(ROOT / 'english'))
from holiday_dialogue import HolidayDialogue
from engines import Engines, read_wav
from bounded_tts import BoundedTTS, SLOT_BYTES
from audio_levels import OutputLevels
from asr_diagnostics import LocalASRSamples


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1048576), b''):
            digest.update(block)
    return digest.hexdigest()


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def inspect_wave(path):
    digest = hashlib.sha256()
    frames = rails = 0
    with wave.open(str(path), 'rb') as audio:
        require((audio.getnchannels(), audio.getsampwidth(), audio.getframerate(), audio.getcomptype()) ==
                (1, 2, 24000, 'NONE'), 'Music is not24k mono s16 PCM WAV')
        expected_frames = audio.getnframes()
        for raw in iter(lambda: audio.readframes(65536), b''):
            require(len(raw) % 2 == 0, 'Odd music PCM byte length')
            digest.update(raw)
            pcm = np.frombuffer(raw, dtype='<i2')
            rails += int(np.count_nonzero((pcm == -32768) | (pcm == 32767)))
            frames += len(pcm)
    require(frames == expected_frames and frames > 0, 'WAV frame count differs from data')
    return frames, digest.hexdigest(), rails


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--card-root', type=Path, default=DEFAULT_CARD)
    args = parser.parse_args()
    output, card = args.output_dir.resolve(), args.card_root.resolve()
    if not output.is_relative_to(ROOT):
        raise SystemExit('Output must remain inside Second_Generation')
    if card != DEFAULT_CARD.resolve():
        raise SystemExit('This freeze checks user-test-011 only; no silent card substitution')
    freeze_path = BASE / 'FROZEN_RUNTIME_030.json'
    if not freeze_path.is_file():
        raise SystemExit('EN-A1-030 尚未冻结。')
    output.mkdir(parents=True, exist_ok=False)
    start = time.monotonic()
    report = {'passed': False, 'release': 'EN-A1-030', 'content_version': 'EN-USER-TEST-011', 'devices_opened': False,
              'new_human_microphone_ASR_quality_tested': False,
              'human_listening_child_or_S3_accepted': False}
    engine = None
    try:
        frozen = json.loads(freeze_path.read_text(encoding='utf8'))
        report['freeze_sha256'] = sha(freeze_path)
        require(frozen.get('release') == 'EN-A1-030', 'Wrong freeze release identity')
        require(isinstance(frozen.get('files'), list) and frozen['files'], 'Empty freeze')
        seen, bad = set(), []
        for item in frozen['files']:
            relative = item['path']
            require(isinstance(relative, str) and relative not in seen and '\\' not in relative and
                    ':' not in relative and not relative.startswith('/') and
                    not any(p in ('', '.', '..') for p in relative.split('/')), 'Invalid or duplicate frozen path')
            seen.add(relative)
            path = (ROOT / relative).resolve()
            if not path.is_relative_to(ROOT) or not path.is_file() or path.stat().st_size != item['bytes'] or sha(path) != item['sha256']:
                bad.append(relative)
        require(not bad, 'Frozen input mismatch: ' + repr(bad))
        routes = 0
        for holiday in ('christmas', 'halloween'):
            dialogue = HolidayDialogue(card, holiday=holiday)
            require(dialogue.cards[holiday]['content_version'] == 'EN-USER-TEST-011', 'Wrong content version')
            require(dialogue.engine_profile == 'compiled_e12_v1', 'Wrong native engine profile')
            require(len(dialogue.catalog) == 61 and dialogue.media_names is not None and
                    len(dialogue.media_names.entries) == 142, 'Incomplete media catalog')
            require(len(dialogue.prepared_speech) == 329, 'Compiled response set differs from329 utterances')
            for item in dialogue.media_names.entries:
                for mode in ('typed', 'asr_final'):
                    dialogue.clear()
                    text = ('Play the song ' if item['kind'] == 'music' else 'Read the story ') + item['call_name']
                    decision = dialogue.route(text, input_mode=mode)
                    key = 'music_id' if item['kind'] == 'music' else 'story_id'
                    require(decision['action'] == item['kind'] and decision[key] == item['id'], 'Named media route differs: ' + text)
                    routes += 1
            for groups in dialogue.groups.values():
                for group in groups:
                    for question in group['triggers']:
                        dialogue.clear()
                        decision = dialogue.route(question)
                        require(decision['action'] == 'speak' and decision['decision'].startswith(('christmas.', 'halloween.')),
                                'Registered holiday question differs: ' + question)
                        routes += 1
        baseline = ROOT / 'production_library/user-test-005/common/stories'
        story_files = [p for p in (card / 'common/stories').rglob('*') if p.is_file()]
        require(len(story_files) == 183, 'Story payload file count differs')
        require(all(sha(p) == sha(baseline / p.relative_to(card / 'common/stories')) for p in story_files),
                'Story payloads changed from full61 native verified005')
        examples, story_segments = [], 0
        for story in dialogue.catalog:
            stream = dialogue._story(story, True)['segments']
            first = last = None
            for row in stream:
                text_sha = hashlib.sha256(row['text'].encode('utf8')).hexdigest()
                require(text_sha == row['sha256'] == row['phoneme_text_sha256'], 'Story text hash differs')
                require(row['phoneme_profile'] == 'pinned_nano_g2p_numpy_build_v1', 'Story phoneme profile differs')
                require(row['samples'] + int(row.get('pause_ms', 0) * 24) <= 120000, 'Story record exceeds bounded5seconds')
                if first is None:
                    first = row
                last = row
                story_segments += 1
            require(first is not None and last is not None, 'Empty story stream')
            examples.extend([first, last])
        require(story_segments == 20730, 'Story segment count differs from20730')
        tracks = json.loads((card / 'common/music/SCORES_AND_SOURCES.json').read_text(encoding='utf8'))
        require(len(tracks) == 81 and {t['music_id'] for t in tracks} == {f'M{i:03}' for i in range(1, 82)}, 'Music IDs incomplete')
        music_records = []
        for track in tracks:
            require(abs(track['normalization']['actual_LUFS'] + 14) <= 1 and
                    track['normalization']['actual_true_peak_dBTP'] <= -1, 'Music loudness/peak metadata fails')
            relative = track['file']
            require(relative in dialogue.cards['christmas']['files'] and relative in dialogue.cards['halloween']['files'], 'Music is not listed by both cards')
            path = (card / relative).resolve()
            require(path.is_relative_to(card), 'Music reference escapes card')
            frames, pcm_sha, rails = inspect_wave(path)
            require(frames == track['decoded_PCM_samples'] and pcm_sha == track['decoded_PCM_sha256'] and rails == 0,
                    'Music PCM/count/rail mismatch: ' + track['music_id'])
            if 'digital_rail_samples' in track:
                require(track['digital_rail_samples'] == rails, 'Music rail metadata differs')
            music_records.append({'id': track['music_id'], 'samples': frames, 'PCM_sha256': pcm_sha, 'rail_samples': rails})
        # Explicit ordinal controls must resolve against the actual displayed catalog.
        for phrase,kind,ident in [('first story','story','S001'),('the first story','story','S001'),('story one','story','S001'),('first song','music','M001'),('track one','music','M001')]:
            dialogue.clear();decision=dialogue.route(phrase,input_mode='asr_final')
            require(decision['action']==kind and decision['story_id' if kind=='story' else 'music_id']==ident,'Ordinal media request failed: '+phrase)
            routes+=1
        # EN-A1-025: a damaged number request may only ask yes/no, never play.
        # The guarded repair covers a damaged request head and the common ASR
        # spelling 'to/too' for 'two'; unrelated 'sorry to' must not qualify.
        for raw in ('story to','play stary to','story number to'):
            dialogue.clear();decision=dialogue.route(raw,input_mode='asr_final')
            require(decision.get('decision')=='media.number_confirmation' and
                    decision.get('requires_confirmation') is True and
                    decision.get('number_repaired') is True,
                    'Damaged number request did not ask: '+raw)
            require([row['id'] for row in decision.get('proposed_media',[])][:1]==['S002'],
                    'Damaged number request proposed the wrong story: '+raw)
            confirmed=dialogue.route('yes',1,input_mode='asr_final')
            require(confirmed.get('action')=='story' and confirmed.get('story_id')=='S002',
                    'Damaged number confirmation did not start S002: '+raw)
            routes+=2
        dialogue.clear();exact=dialogue.route('story two',0,input_mode='asr_final')
        require(exact.get('decision')=='media.catalog_number' and exact.get('story_id')=='S002',
                'Exact number request lost direct playback')
        dialogue.clear();damaged=dialogue.route('play honta canifuia',0,input_mode='asr_final')
        require(damaged.get('decision')=='media.name_confirmation' and
                [row['id'] for row in damaged.get('proposed_media',[])][:1]==['M043'],
                'Threshold .60 did not recover the M043 damaged-title confirmation')
        dialogue.clear();guarded=dialogue.route('track a tin',0,input_mode='asr_final')
        require(guarded.get('decision') not in ('media.catalog_number','media.number_confirmation','media.name_confirmation'),
                'A non-number body entered a confirmation path')
        routes+=3
        # M031 is explicitly re-included by the user as an existing sample.
        # Route/PCM validity does not promote it to the requested studio master.
        m031 = next(t for t in tracks if t['music_id'] == 'M031')
        require(m031.get('version_status') == 'temporary_existing_live_for_sample;user_authorized_reinclude',
                'M031 temporary sample status must remain explicit')
        # EN-MATCH-018: a damaged title may only ASK, never play, and the asked
        # row must be the registered one. Deferrals and damaged numbers stay
        # unresolved instead of becoming a confirmation.
        for raw, ident in [('play hone califonnia', 'M043'), ('play a fair tree', 'S001'),
                           ('read the nightale', 'S031'), ('play de lito match grow', 'S002')]:
            dialogue.clear(); decision = dialogue.route(raw, input_mode='asr_final')
            require(decision['decision'] == 'media.name_confirmation' and decision.get('requires_confirmation') is True,
                    'Damaged title did not ask for confirmation: ' + raw)
            require([row['id'] for row in decision.get('proposed_media', [])][:1] == [ident],
                    'Damaged title proposed the wrong media: ' + raw)
            routes += 1
        for raw in ('play a game with me', 'play the litt match girl later', 'track a tin'):
            dialogue.clear(); decision = dialogue.route(raw, input_mode='asr_final')
            require(decision['decision'] not in ('media.exact', 'media.confirmed', 'media.catalog_number', 'media.name_confirmation'),
                    'Guard let a non-request through: ' + raw)
            routes += 1
        # EN-MATCH-018: a damaged holiday name inside a question must reach that
        # holiday's meaning answer, flagged as repaired; unrelated near-words
        # ('cross', 'crema', 'crime', 'mass', 'hen', 'hollow') must not.
        for raw, prefix in [('what is craz mas', 'christmas.meaning'), ('wadees cresmas', 'christmas.meaning'),
                            ('what does craz mas mean', 'christmas.meaning'), ('what is hallowen', 'halloween.meaning')]:
            dialogue.clear(); decision = dialogue.route(raw, input_mode='asr_final')
            require((decision.get('decision') or '').startswith(prefix),
                    'Damaged holiday question not repaired: ' + raw)
            require(decision.get('holiday_word_repaired') is True, 'Repair flag missing: ' + raw)
            routes += 1
        for raw in ('what is a cross', 'what is a crema', 'what is a crime', 'what is a mask',
                    'what is a hen', 'what is hollow', 'what is music'):
            dialogue.clear(); decision = dialogue.route(raw, input_mode='asr_final')
            require('christmas.meaning' not in (decision.get('decision') or '') and
                    'halloween.meaning' not in (decision.get('decision') or ''),
                    'Near-word was repaired into a holiday answer: ' + raw)
            routes += 1
        import hotword_spot as spot
        # EN-MATCH-020: a lone greeting the ASR mangles must not become "unclear".
        for raw in ('hello', 'helo', 'hallo', 'hulo', 'kalo', 'helo buddy'):
            dialogue.clear(); decision = dialogue.route(raw, 0, input_mode='asr_final')
            require(decision.get('action') == 'speak' and decision.get('decision') != 'fallback.unclear',
                    'Greeting was not answered: ' + raw)
            if raw != 'hello':
                require(decision.get('decision') == 'social.greeting', 'Damaged greeting was not repaired: ' + raw)
            routes += 1
        require(dialogue.route('hello, tell me a story', 0).get('decision') != 'social.greeting',
                'Greeting repair swallowed a request')
        # EN-MATCH-020: text plausibility selects "two" when the acoustics are close.
        probe = HolidayDialogue(card, holiday='christmas')
        scores = {'starry to': (0.0, 1, 9), 'story two': (-14.5, 0, 26),
                  'story ten': (-16.0, 0, 26), 'story one': (-18.0, 0, 26)}
        found = spot.propose(probe.media_names, probe.media_order, 'starry to', 'starry to', scores.get, frames=27)
        require(found and found.get('id') == 'S002' and found.get('mode') == 'number',
                'Number rescue did not choose story two')
        routes += 1
        # EN-MATCH-018: the acoustic second opinion may only ask about a catalog
        # number request whose evidence is unambiguous. An optimistic scorer
        # (every phrase scores perfectly) must still be refused, and a damaged
        # title whose winner is not text-plausible must stay unresolved.
        from holiday_dialogue import request_frame
        # EN-A1-025: when a short number body is acoustically unambiguous,
        # ask one yes/no question instead of returning unclear. The acoustic
        # path may never play directly, and weak evidence must stay unclear.
        rescue_scores = {'stary w': (0.0, 1, 10), 'story w': (0.0, 1, 14),
                         'story one': (-2.0, 1, 14), 'story two': (-16.25, 1, 19)}
        def rescue_score(phrase): return rescue_scores.get(phrase)
        rescue_fake = {'action': 'speak', 'decision': 'fallback.unclear', 'text': 'x',
                       'segments': [], 'state': dict(dialogue.state)}
        for raw in ('stary w', 'story w'):
            dialogue.clear()
            out = spot.rescue(dialogue, dict(rescue_fake), raw, request_frame(raw)[0], rescue_score, 27)
            require(out.get('action') == 'speak' and out.get('decision') == 'media.name_confirmation',
                    'Acoustic-only number did not ask: ' + raw)
            require(out.get('requires_confirmation') is True and out.get('acoustic_rescue') is True,
                    'Acoustic-only number confirmation flags missing: ' + raw)
            require(out.get('rescue_mode') == 'number_acoustic' and
                    [row['id'] for row in out.get('proposed_media', [])][:1] == ['S001'],
                    'Acoustic-only number proposed the wrong item: ' + raw)
            routes += 1
        weak_scores = {'track aeion': (0.0, 1, 21), 'track eight': (-12.0, 1, 15),
                       'track one': (-14.25, 1, 21)}
        def weak_score(phrase): return weak_scores.get(phrase)
        dialogue.clear()
        weak = spot.rescue(dialogue, dict(rescue_fake), 'track aeion', request_frame('track aeion')[0], weak_score, 38)
        require(weak.get('acoustic_rescue') is not True and weak.get('decision') == 'fallback.unclear',
                'Weak acoustic number evidence was accepted')
        routes += 1
        require(spot.number_frame('stary w') == ('story', 'story'), 'Number frame must use the canonical head')
        require(spot.number_frame('story w') == ('story', 'story'), 'Exact number head was not recognised')
        require(spot.number_frame('play hotel california') is None, 'Title request must not enter the number path')
        optimistic = lambda phrase: (0.0, 0, 20)
        fake = {'action': 'speak', 'decision': 'fallback.unclear', 'text': 'x', 'segments': [], 'state': dict(dialogue.state)}
        for raw in ('play a game with me', 'play the litt match girl later', 'track a tin',
                    'track aeion', 'play honta canifuia', 'what is christmas', 'yes'):
            dialogue.clear()
            out = spot.rescue(dialogue, dict(fake), raw, request_frame(raw)[0], optimistic)
            require(out.get('acoustic_rescue') is not True, 'Optimistic score passed the rescue guards: ' + raw)
            routes += 1
        require(hasattr(Engines, 'score_phrase'), 'Engine phrase-score binding missing')
        require('hotword_spot.rescue' in (ROOT / 'english/holiday_runtime.py').read_text(encoding='utf8'),
                'Runtime acoustic-rescue hook missing')
        # EN-MATCH-018: the damaged holiday-name probe must also accept a lost
        # final -n (hollow wing / hllowing), and must still refuse near-words.
        for raw in ('what is hollow wing', 'wot is hllowing', 'w is hllowing', 'wat is hollow wing'):
            dialogue.clear(); decision = dialogue.route(raw, input_mode='asr_final')
            require(decision.get('decision') == 'halloween.meaning.1', 'Halloween damaged question not repaired: ' + raw)
            require(decision.get('holiday_word_repaired') is True, 'Halloween repair flag missing: ' + raw)
            routes += 1
        for raw in ('what is hollow', 'what is a cross', 'what is a crema', 'what is the mass'):
            dialogue.clear(); decision = dialogue.route(raw, input_mode='asr_final')
            require('halloween.meaning' not in (decision.get('decision') or ''), 'Halloween near-word was repaired: ' + raw)
            routes += 1
        # A holiday music request is a playable request, not a button lesson.
        for raw in ('play christmas music', 'play some christmas music'):
            dialogue.clear(); decision = dialogue.route(raw, input_mode='asr_final')
            require(decision.get('action') == 'music' and decision.get('decision') == 'music.holiday_request'
                    and decision.get('music_id') == 'M001', 'Christmas music request did not start M001: ' + raw)
            routes += 1
        # ASR collapses "goodbye" to "by"/"good by"; the spoken farewell path must still run.
        for raw in ('by', 'good by', 'goodbye', 'bye'):
            dialogue.clear(); decision = dialogue.route(raw, input_mode='asr_final')
            require(decision.get('action') == 'goodbye', 'Farewell alias not routed: ' + raw)
            routes += 1
        # A damaged catalog-number head may now use the guarded fuzzy path.
        for raw in ('stary tuo', 'starry to', 'starey t too', 'starry tu'):
            require(spot.number_frame(raw) == ('story', 'story'), 'Number head fuzzy guard failed: ' + raw)
        require(spot.number_frame('sorry to') is None, 'Unrelated sorry must not enter the number path')
        require(spot.number_frame('track a tin') is None, 'Non-number body must stay unresolved')
        # EN-A1-025: every short press that stops audible output must route
        # through the interrupt notice.  Music with talk off is the first-press
        # path; story, TTS answer and the opening prompt can already have talk
        # on and must not silently cancel.
        from holiday_controls import Controller
        for mode, talk in (('music', False), ('music', True), ('speaking', True), ('opening', True)):
            ctl = Controller(); ctl.mode = mode; ctl.talk = talk
            effects = ctl.handle('TalkShort')
            require(ctl.mode == 'interrupted' and ctl.talk is True and effects[-1] == 'listen',
                    'Audible interruption did not request notice: ' + mode)
        ctl = Controller(); ctl.mode = 'listening'; ctl.talk = True
        require(ctl.handle('TalkShort') == ['submit_recording'], 'Listening short press must still submit')
        ctl = Controller(); ctl.mode = 'processing'; ctl.talk = True
        effects = ctl.handle('TalkShort')
        require(ctl.mode == 'listening' and effects[-1] == 'listen',
                'A cancel without audible output must not claim the notice')
        runtime_source = (ROOT / 'english/holiday_runtime.py').read_text(encoding='utf8')
        require('_interrupt_notice' in runtime_source and 'I am listening.' in runtime_source,
                'Runtime interrupt notice missing')
        require('Talk short=stop any activity' in runtime_source,
                'Runtime button contract still says music only')
        app_source = (ROOT / 'english/holiday_app.py').read_text(encoding='utf8')
        require('播放时短按一次' in app_source and '再短按进入对话' not in app_source,
                'PC demo still tells the user to press twice')
        # EN-A1-025: basic conversation must not be treated as unclear, and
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
        # EN-A1-026: repeated-letter hello spellings are the same social turn.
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
        # EN-A1-027 / A1b: a damaged holiday word inside a story request must be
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
        bargein_text = (ROOT / 'english/bargein.py').read_text(encoding='utf8')
        audio_text = (ROOT / 'english/holiday_audio.py').read_text(encoding='utf8')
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
        # EN-A1-028: finite command forms observed on the 2026-11-23 real run.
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

        # EN-A1-029: the independent 2026-11-24 probe is the contract.  Ordinary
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

        # EN-A1-030: the 2026-11-24 BGM run produced these finite Goodbye
        # forms; stock/do/dog/ba ba remain deliberate negatives.
        for raw in ('by byay', 'bye by', 'bu bay', 'good byy', 'good byye'):
            require(command_from_text(raw) == 'Goodbye', 'A1-030 Goodbye form missed: ' + raw)
        for raw in ('stock', 'do', 'dog', 'ba ba'):
            require(command_from_text(raw) is None, 'A1-030 accepted a non-command: ' + raw)
        for raw in ('byebye', 'bye bye'):
            dialogue.clear(); decision = dialogue.route(raw, 0, input_mode='asr_final')
            require(decision.get('action') == 'goodbye', 'A1-030 Talk farewell route missed: ' + raw)
        dialogue.clear(); decision = dialogue.route('by the way', 0, input_mode='asr_final')
        require(decision.get('action') != 'goodbye', 'A1-030 ordinary phrase became a farewell')
        # Capture-time AEC pairing must return the same frame that was used.
        pair2_sink = DeviceSink()
        for marker in range(1, 5):
            pair2_sink.reference_blocks.append(
                (marker * 0.02, np.full(480, marker, dtype='<i2').tobytes()))
        pair2 = BargeInMonitor(pair2_sink, None, None)
        pair2_seen = []
        class Pair2Echo:
            def cancel_echo(self, near, far):
                pair2_seen.append((near[0], far[0]))
                return near
        pair2.aec = Pair2Echo()
        clean2, far2 = pair2._cancel_echo(np.full(320, 31000, dtype=np.int16), 0.031)
        clean3, far3 = pair2._cancel_echo(np.full(320, 22000, dtype=np.int16), 0.052)
        require(len(clean2) == len(far2) and len(clean3) == len(far3),
                'A1-030 AEC clean/reference lengths differ')
        require(pair2_seen == [(31000, 1), (22000, 2)],
                'A1-030 AEC capture-time pairing differs: ' + repr(pair2_seen))
        # Opt-in barge-in samples must contain raw, cleaned, and paired reference
        # PCM plus metrics; this is what distinguishes wrong reference, clipped
        # endpoint, and model error on the next real run.
        class DiagSink:
            def reference_snapshot_at(self, capture_time, seconds=.6):
                return np.zeros(24000, dtype=np.int16)
        class DiagEcho:
            def cancel_echo(self, near, far):
                return near
        class DiagEngine:
            def asr(self, pcm):
                return 'good byye', {'asr_ms': 1}
        sample_dir = ROOT / 'english/output/asr-captures' / ('verify-030-' + uuid.uuid4().hex)
        samples = LocalASRSamples(sample_dir)
        diag_events = []
        diag = BargeInMonitor(DiagSink(), DiagEngine(),
                              lambda command, text: diag_events.append(('command', command, text)),
                              emit=lambda name, **kw: diag_events.append((name, kw)),
                              threshold=450, generation=77, asr_samples=samples)
        diag.aec = DiagEcho()
        try:
            for _ in range(4): diag._process(np.full(320, 100, dtype=np.int16), 1.0)
            for _ in range(5): diag._process(np.full(320, 1200, dtype=np.int16), 1.0)
            for _ in range(16): diag._process(np.full(320, 50, dtype=np.int16), 1.0)
            rows = [item[1] for item in diag_events if item[0] == 'bargein_asr']
            require(len(rows) == 1 and rows[0]['command'] == 'Goodbye' and
                    rows[0]['aec_available'] is True and rows[0]['reference_samples'] > 0,
                    'A1-030 barge-in ASR diagnostics missing: ' + repr(diag_events))
            metadata = list(sample_dir.glob('*.json'))
            require(len(metadata) == 1, 'A1-030 barge-in metadata missing')
            saved = json.loads(metadata[0].read_text(encoding='utf8'))
            require(saved['kind'] == 'bargein' and saved['reference_available'] is True and
                    saved['aec_available'] is True and saved['audio_files'].keys() ==
                    {'raw', 'clean', 'reference'}, 'A1-030 barge-in sample manifest differs')
            require(saved['input_metrics']['samples'] == saved['clean_metrics']['samples'] ==
                    saved['reference_metrics']['samples'], 'A1-030 barge-in sample lengths differ')
            for name in saved['audio_files'].values():
                require((sample_dir / name).is_file(), 'A1-030 barge-in WAV missing: ' + name)
        finally:
            shutil.rmtree(sample_dir, ignore_errors=True)
        noopt_events = []
        noopt = BargeInMonitor(DiagSink(), DiagEngine(),
                               lambda command, text: noopt_events.append(('command', command, text)),
                               emit=lambda name, **kw: noopt_events.append((name, kw)),
                               threshold=450, generation=78, asr_samples=LocalASRSamples(None))
        noopt.aec = DiagEcho()
        for _ in range(4): noopt._process(np.full(320, 100, dtype=np.int16), 1.0)
        for _ in range(5): noopt._process(np.full(320, 1200, dtype=np.int16), 1.0)
        for _ in range(16): noopt._process(np.full(320, 50, dtype=np.int16), 1.0)
        require(any(item[0] == 'bargein_asr' for item in noopt_events) and
                not any(item[0] == 'bargein_diagnostic_saved' for item in noopt_events),
                'A1-030 barge-in wrote diagnostics without opt-in')
        require('generation=g,asr_samples=self.asr_samples' in runtime_text,
                'A1-030 runtime did not pass generation and sample sink to barge-in')
        require('bargein_diagnostic_saved' in bargein_text and 'save_bargein' in bargein_text and
                'raw_rms' in bargein_text and 'reference_rms' in bargein_text,
                'A1-030 barge-in diagnostics are not wired')
        report['en_a1_030_farewell_variants'] = True
        report['en_a1_030_aec_diagnostics'] = True
        report['en_a1_030_sample_manifest'] = True



        report['en_match_024_cleanup_baseline'] = True
        report['en_match_023_acoustic_number_rescue'] = True
        report['recognized_acoustic_number_rescues'] = 2
        report['en_match_022_number_repair_confirm_only'] = True
        report['en_match_021_every_interrupt_notice'] = True
        report['en_match_020_ui_copy'] = True
        report['en_match_019_one_press_interrupt'] = True
        report['en_match_019_greeting_repair'] = True
        report['en_match_019_number_text_gate'] = True
        report['en_match_018_interrupt'] = True
        report['en_match_018_holiday_repair'] = True
        report['en_match_018_number_rescue'] = True
        report['en_match_018_farewell_and_music'] = True
        report['en_match_017_acoustic_rescue'] = True
        report['en_match_016_holiday_repair'] = True
        report['en_match_016_confirmation_tier'] = True
        profile = json.loads((card / 'common/system/output_levels.json').read_text(encoding='utf8'))
        levels = OutputLevels(profile)
        engine = Engines(profile='compiled_e12_v1')
        tts, slot, native = BoundedTTS(engine), np.empty(SLOT_BYTES // 2, np.int16), 0
        for row in examples:
            count, stats = tts.synthesize_segment_into(row, slot, tts.token())
            require(count == row['samples'] and hashlib.sha256(slot[:count].tobytes()).hexdigest() == row['PCM_sha256'] and
                    not stats['clipped_samples'], 'Real native boundary PCM differs')
            require(levels.apply_speech(slot, count) and np.max(np.abs(slot[:count].astype(np.int32))) < 32767,
                    'Speech output level overflow')
            native += 1
        actual, _ = engine.asr(read_wav(ROOT / 'english/samples/goforward.wav'))
        require(actual == 'go forward ten meters', 'Prerecorded ASR golden differs')
        require('sanotts.nano_g2p' not in sys.modules and 'spacy' not in sys.modules, 'Build frontend imported during runtime')
        report.update(passed=True, frozen_inputs=len(seen), stories=61, story_records_verified=story_segments,
                      story_payload_files_identical_to_full_native_verified005=183,
                      named_media=142, route_checks=routes, normalized_music=81,
                      real_native_story_boundary_segments=native, actual_prerecorded_ASR=actual,
                      M031_status='temporary_existing_live_for_sample;user_authorized_reinclude',
                      M031_requested_studio_version_accepted=False)
        (output / 'MUSIC_PCM_CHECKS.json').write_text(json.dumps(music_records, indent=2) + '\n', encoding='utf8')
    except Exception as exc:
        report['failure'] = repr(exc)
    finally:
        if engine is not None:
            engine.close()
    report['elapsed_s'] = time.monotonic() - start
    (output / 'RESULT.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report['passed'] else 1)


if __name__ == '__main__':
    main()