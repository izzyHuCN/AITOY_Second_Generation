"""Evaluate a conservative ASR second opinion for explicit media requests."""
from pathlib import Path
import re
import sys
import wave

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
RESEARCH = ROOT / 'transition-20261117/en-asr-013/decoder-research'
sys.path.insert(0, str(RESEARCH))
from probe_full_phrases import (
    C, BoundedTTS, Engines, OutputLevels, SLOT_BYTES, candidates, json, np,
    normalize, sha, subprocess, write,
)
from full_phrase import TrieScorer, sequence_score
from holiday_dialogue import HolidayDialogue

CARD = ROOT / 'production_library/user-test-011'
CAPTURES = ROOT / 'english/output/asr-captures/89373eaf03bc4c03b85b675aa6999177'
MODEL = ROOT / 'english/models/citrinet256_int4.mmrt'
MEDIA = ('story:', 'music:')
FRAMES = re.compile(r'^(?:(play|read)\s+(?:me\s+)?(?:the\s+)?|(?:track|song|story)\s+)(\S.*)$')
BLOCKED = re.compile(r'\b(?:not|never|said|says|told|would|will|was|were|instead|then|and then|because)\b')


def policy(raw, candidate, margin, cost, blank):
    """Suggest only. A standalone control or catalog item cannot gain authority."""
    text = normalize(raw)
    if not FRAMES.fullmatch(text) or BLOCKED.search(text):
        return 'no_explicit_media_request'
    if not candidate['identity'].startswith(MEDIA):
        return 'non_media_candidate'
    if text.startswith(('track ', 'song ', 'story ')):
        # A wrong number often targets a real but unrelated story or track.
        # Keep the existing exact ordinal response and leave uncertain numbers unresolved.
        return 'unresolved_number_request'
    if text.startswith('read ') and not candidate['identity'].startswith('story:'):
        return 'wrong_media_kind'
    if margin < 8 or cost < -0.85 or blank < 20:
        return 'insufficient_separation'
    return 'suggest_confirmation'


def capture_rows():
    old = json.loads((RESEARCH / 'full-phrase-experiment-001/RESULT.json').read_text(encoding='utf8'))
    for row in old['results']:
        if row['kind'] != 'historical_user':
            continue
        path = CAPTURES / row['input']
        with wave.open(str(path), 'rb') as source:
            assert (source.getnchannels(), source.getsampwidth(), source.getframerate()) == (1, 2, 16000)
            pcm = np.frombuffer(source.readframes(source.getnframes()), np.int16).copy()
        yield row['user_confirmed_reference'], row['expected_identity'], pcm


def synthesize(cases=None):
    cases = cases if cases is not None else {
        'holdout_request': [
            ('Play the little match girl.', 'story:S002'), ('Read the nightingale.', 'story:S031'),
            ('Play hotel california.', 'music:M043'), ('Play purple rain.', 'music:M020'),
            ('Track eighteen.', 'music:M018'), ('Track eighty one.', 'music:M081'),
            ('Story eleven.', 'story:S011'),
        ],
        'holdout_negative': [
            ('Play a game with me.', None), ('Play the radio in the kitchen.', None),
            ('Read the sign on the door.', None), ('Read the weather report.', None),
            ('Play no music today.', None), ('Do not play the piano.', None),
            ('I like purple rain.', None), ('My brother said play purple rain.', None),
            ('The little match girl made me sad.', None), ('The first story was too long.', None),
            ('What is the name of that story?', None), ('Tell my sister about the story.', None),
            ('I want a glass of milk.', None), ('Read my homework.', None),
            ('Play the music from the movie.', None), ('Please play soccer with me.', None),
            ('Play the little match girl later.', None), ('Play purple rain and then stop.', None),
            ('Play the purple train song.', None), ('Read the story about my dog.', None),
        ],
    }
    engine = Engines(profile='compiled_e12_v1')
    tts = BoundedTTS(engine)
    profile = OutputLevels(json.loads((CARD/'common/system/output_levels.json').read_text(encoding='utf8')))
    slots = np.empty(SLOT_BYTES//2, np.int16)
    try:
        for kind, entries in cases.items():
            for sentence, expected in entries:
                try:
                    n, _ = tts.synthesize_into(sentence, slots, tts.token())
                    profile.apply_speech(slots, n)
                    p = subprocess.run([str(ROOT/'english/tools/audio/ffmpeg.exe'), '-nostdin',
                        '-v', 'error', '-f', 's16le', '-ar', '24000', '-ac', '1', '-i', 'pipe:0',
                        '-ar', '16000', '-f', 's16le', 'pipe:1'],
                        input=slots[:n].tobytes(), capture_output=True, check=True)
                    yield kind, sentence, expected, np.frombuffer(p.stdout, np.int16).copy()
                except Exception as exc:
                    yield kind, sentence, expected, repr(exc)
    finally:
        engine.close()


def main():
    out = BASE / 'confirmation-experiment-001'
    out.mkdir(exist_ok=False)
    protected = [MODEL, ROOT/'english/build/babytalk_host_compiled.dll', *sorted(CAPTURES.glob('utterance_*'))]
    before = {p: sha(p) for p in protected}
    inputs = [('historical_user', *row) for row in capture_rows()] + list(synthesize())
    inputs += [
        ('non_speech', 'silence', None, np.zeros(32000, dtype=np.int16)),
        ('non_speech', 'noise', None, np.random.default_rng(102).normal(0, 340, 32000).astype(np.int16)),
    ]
    dll = C.CDLL(str(RESEARCH/'asr_lattice_probe.dll'))
    dll.host_open.argtypes = [C.c_char_p]
    dll.host_asr.argtypes = [C.POINTER(C.c_int16), C.c_int, C.c_char_p, C.c_int, C.POINTER(C.c_double)]
    dll.research_lattice.argtypes = [C.POINTER(C.c_int8), C.c_int, C.POINTER(C.c_int)]
    dll.research_vocab.argtypes = [C.c_int]
    dll.research_vocab.restype = C.c_char_p
    assert dll.host_open(str(MODEL).encode()) == 0
    dialogue = HolidayDialogue(CARD)
    rows = []
    try:
        scorer = TrieScorer(candidates(), [dll.research_vocab(i).decode() for i in range(256)])
        for kind, reference, expected, pcm in inputs:
            if isinstance(pcm, str):
                rows.append(dict(kind=kind, reference=reference, expected=expected, fixture_error=pcm))
                continue
            raw = C.create_string_buffer(1024)
            times = (C.c_double*3)()
            assert dll.host_asr(pcm.ctypes.data_as(C.POINTER(C.c_int16)), len(pcm), raw, len(raw), times) == 0
            meta = (C.c_int*4)()
            count = dll.research_lattice(None, 0, meta)
            lattice = np.empty(count, np.int8)
            assert dll.research_lattice(lattice.ctypes.data_as(C.POINTER(C.c_int8)), count, meta) == count
            lp = lattice.reshape(meta[0], 257).astype(np.float64)*2.0**meta[2]
            lp -= lp.max(axis=1, keepdims=True)
            lp -= np.log(np.exp(lp).sum(axis=1, keepdims=True))
            scores = scorer.score(lp)
            ranked = np.argsort(scores)[::-1]
            best = ranked[0]
            candidate = scorer.rows[best]
            other = next(i for i in ranked if scorer.rows[i]['identity'] != candidate['identity'])
            collapsed = []
            prior = None
            for token in np.argmax(lp, axis=1):
                if token != prior and token != 256:
                    collapsed.append(token)
                prior = token
            margin = float(scores[best] - scores[other])
            cost = float((scores[best] - sequence_score(lp, collapsed, 256))/len(lp))
            blank = float(scores[best] - lp[:, 256].sum())
            original = raw.value.decode()
            dialogue.clear()
            decision = dialogue.route(original, input_mode='asr_final')
            action = decision['action']
            identity = f"{action}:{decision[action + '_id']}" if action in ('story', 'music') else None
            prior_candidates = {f"{r['kind']}:{r['id']}" for r in decision.get('proposed_media', [])}
            eligible = action == 'speak' and decision.get('decision') in ('fallback.unclear','media.name_unknown','stories.name_unclear')
            gate = policy(original, candidate, margin, cost, blank) if eligible else 'existing_route'
            row = dict(kind=kind, reference=reference, expected=expected, raw=original, baseline=identity,
                       baseline_suggestions=sorted(prior_candidates), action_decision=decision.get('decision'),
                       top=candidate, margin=margin, candidate_vs_greedy_per_frame=cost, candidate_vs_blank=blank,
                       gate=gate, extra_suggestion=candidate['identity'] if gate=='suggest_confirmation' else None)
            rows.append(row)
    finally:
        dll.host_close()
    assert before == {p: sha(p) for p in protected}
    summary = {}
    for kind in sorted({r['kind'] for r in rows}):
        group = [r for r in rows if r['kind']==kind and 'fixture_error' not in r]
        summary[kind] = {
            'evaluated': len(group),
            'fixture_errors': sum('fixture_error' in r for r in rows if r['kind']==kind),
            'baseline_actions': sum(r['baseline'] is not None for r in group),
            'baseline_correct_media_actions': sum(r['baseline'] is not None and r['baseline']==r['expected'] for r in group),
            'added_suggestions_correct': sum(r['extra_suggestion'] is not None and r['extra_suggestion']==r['expected'] for r in group),
            'added_suggestions_wrong': sum(r['extra_suggestion'] is not None and r['extra_suggestion']!=r['expected'] for r in group),
        }
    write(out/'RESULT.json', dict(summary=summary, production_changed=False,
                                 human_reference_data='historical development only', results=rows))
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
