from pathlib import Path
import difflib, shutil

BASE = Path(__file__).resolve().parents[3] / 'english'
WORK = Path(__file__).resolve().parent
NEW = WORK / 'new' / 'english'
PATCH = WORK.parent / 'a1_grammar.patch'

FILES = ['hotword_spot.py', 'holiday_dialogue.py', 'router.py', 'media_names.py']


def change(path, pairs):
    text = path.read_text(encoding='utf8')
    for old, new in pairs:
        if old not in text:
            raise SystemExit('MISSING in %s: %r' % (path.name, old[:120]))
        if text.count(old) != 1:
            raise SystemExit('AMBIGUOUS in %s: %r' % (path.name, old[:120]))
        text = text.replace(old, new)
    path.write_text(text, encoding='utf8', newline='\n')


NEW.mkdir(parents=True, exist_ok=True)
for name in FILES:
    shutil.copy2(BASE / name, NEW / name)

change(NEW / 'hotword_spot.py', [
    ('ACOUSTIC_NUMBER_MAX_BODY=5\n',
     'ACOUSTIC_NUMBER_MAX_BODY=5\nACOUSTIC_NUMBER_MAX_CANDIDATES=256\nTITLE_CANDIDATE_LIMIT=48\nTITLE_PREFILTER_MIN_TEXT=.35\n'),
    ("""def number_word(n):
    if n<20:return CARDINALS[n]
    tens,one=divmod(n,10)
    return TENS[tens*10] if one==0 else TENS[tens*10]+' '+CARDINALS[one]
""",
     """def number_word(n):
    if not 1<=n<=1000:raise ValueError('catalog number out of range')
    if n<20:return CARDINALS[n]
    if n<100:
        tens,one=divmod(n,10)
        return TENS[tens*10] if one==0 else TENS[tens*10]+' '+CARDINALS[one]
    if n==1000:return 'one thousand'
    hundreds,rest=divmod(n,100)
    return CARDINALS[hundreds]+' hundred'+(' '+number_word(rest) if rest else '')
"""),
    ("""            acoustic=[]
            for index,ident in enumerate(order[kind],1):
""",
     """            acoustic=[]
            limit=min(len(order[kind]),ACOUSTIC_NUMBER_MAX_CANDIDATES)
            for index,ident in enumerate(order[kind][:limit],1):
"""),
    ("""    rows=[]
    for entry in media_names.entries:
        if kind_hint!='any' and entry['kind']!=kind_hint:continue
        phrase=_phrase(prefix+entry['call_name'])
        scored=score_phrase(phrase)
        if scored:
            text_score=max(score_title(body,alias,False) for alias in entry['aliases'])
            rows.append(dict(identity=f\"{entry['kind']}:{entry['id']}\",kind=entry['kind'],id=entry['id'],
                             mode='title',phrase=phrase,score=scored[0],span=(scored[1],scored[2]),
                             call_name=entry['call_name'],text_score=round(text_score,3)))
""",
     """    # Text plausibility is cheap; acoustic scoring is not.  Score only the
    # bounded text-plausible candidates, so a 1000-title card stays usable on
    # the ESP32-S3.  The threshold is below TITLE_MIN_TEXT on purpose: the
    # acoustic ranker still has the final say, and the prefilter can only
    # remove a title that already failed the text gate.
    candidates=[]
    for entry in media_names.entries:
        if kind_hint!='any' and entry['kind']!=kind_hint:continue
        text_score=max(score_title(body,alias,False) for alias in entry['aliases'])
        if text_score>=TITLE_PREFILTER_MIN_TEXT:
            candidates.append((text_score,entry))
    candidates.sort(key=lambda pair:pair[0],reverse=True)
    candidates=candidates[:TITLE_CANDIDATE_LIMIT]
    rows=[]
    for text_score,entry in candidates:
        phrase=_phrase(prefix+entry['call_name'])
        scored=score_phrase(phrase)
        if scored:
            rows.append(dict(identity=f\"{entry['kind']}:{entry['id']}\",kind=entry['kind'],id=entry['id'],
                             mode='title',phrase=phrase,score=scored[0],span=(scored[1],scored[2]),
                             call_name=entry['call_name'],text_score=round(text_score,3)))
"""),
])

change(NEW / 'media_names.py', [
    ("""def _parse_number_body(body):
""",
     """def _word_number(value):
    \"\"\"Cardinal words for catalog requests, bounded to 1..1000.\"\"\"
    if value in NUMBER_VALUES:return NUMBER_VALUES[value]
    if value=='one thousand':return 1000
    match=re.fullmatch(r'(one|two|three|four|five|six|seven|eight|nine) hundred(?: (?:and )?(.+))?',value)
    if match:
        rest=0 if match.group(2) is None else NUMBER_VALUES.get(match.group(2))
        if rest is not None and 0<=rest<100:return CARDINALS.index(match.group(1))*100+rest
    return None

def _parse_number_body(body):
"""),
    ("""        value=ORDINAL_VALUES.get(match.group(1))
        if value is None and re.fullmatch(r'\\d+',match.group(1)):value=int(match.group(1))
""",
     """        value=_word_number(match.group(1))
        if value is None:value=ORDINAL_VALUES.get(match.group(1))
        if value is None and re.fullmatch(r'\\d+',match.group(1)):value=int(match.group(1))
"""),
    ("""        value=NUMBER_VALUES.get(match.group(2),ORDINAL_VALUES.get(match.group(2)))
        if value is None and re.fullmatch(r'\\d+',match.group(2)):value=int(match.group(2))
""",
     """        value=_word_number(match.group(2))
        if value is None:value=ORDINAL_VALUES.get(match.group(2))
        if value is None and re.fullmatch(r'\\d+',match.group(2)):value=int(match.group(2))
"""),
])

change(NEW / 'holiday_dialogue.py', [
    (""" 'nice to meet you':'Nice to meet you too!',
 'it is nice to meet you':'Nice to meet you too!'}
""",
     """ 'nice to meet you':'Nice to meet you too!',
 'it is nice to meet you':'Nice to meet you too!',
 'i love you':'I like being your toy friend. What would you like to do?',
 'i like you':'I like you too! What would you like to do?',
 'do you love me':'I am a toy friend, and I like talking with you.',
 'can you sing':'I cannot sing, but I can play a song. You can ask for a song.',
 'tell me a joke':'I do not know a joke yet. I can tell you a story instead.',
 'how old are you':'I am a toy friend, so I do not have an age like you.',
 'where are you from':'I live in this toy with you. I like stories and holiday questions.',
 'are you a robot':'I am a toy friend. I like to talk, read stories, and play songs.',
 'are you real':'I am a toy friend you can talk to. I like stories and songs.',
 'what is your favorite color':'I like bright colors. What is your favorite color?',
 'do you like music':'I like music. You can ask for a song.',
 'i am tired':'Maybe it is time to rest. You can ask for a quiet story.',
 'i am bored':'Would you like a story or a song?',
 'i dont know':'That is okay. We can find something fun to do.'}
"""),
    ("""_GREETING_VARIANTS=re.compile(r'(?:hello|hallo|helo|hulo|hullo|hellow|kalo)(?: buddy)?')
""",
     """_GREETING_VARIANTS=re.compile(r'(?:hello|hallo|helo|hulo|hullo|hellow|kalo|hiya|heya|ello|allo|howdy)(?: buddy)?')
"""),
    ("""        base=self.common.route(text)
        if base.action in ('stop','sleep'):
""",
     """        base=self.common.route(text)
        if n in ('what can you do','what can i ask you','what do you do','how can you help','can you help me'):
            return self._result('speak','You can ask for a story, a song, or a holiday question. Press the talk button and say what you want.',decision='social.capabilities')
        if base.answer_id=='identity.thanks' and not explicit_request:
            return self._result('speak',base.text,decision=base.answer_id)
        if base.action in ('stop','sleep'):
"""),
    ("""        social=social_reply(n)
        if social and base.decision=='unknown':return self._result('speak',social,decision='social.greeting')
""",
     """        social=social_reply(n)
        if social and base.decision=='unknown':return self._result('speak',social,decision='social.greeting')
        damaged_holiday_question=re.fullmatch(r'(?:w|wat|wot|wha|what|wht) (christmas|halloween)',n)
        if damaged_holiday_question:
            holiday=damaged_holiday_question.group(1)
            group=next((g for g in self.groups.get(holiday,[]) if g['topic']=='meaning'),None)
            if group is not None:
                result=self._holiday_start(holiday,group)
                result.update(holiday_word_repaired=True,original_transcript=text)
                return result
"""),
])

change(NEW / 'router.py', [
    ("""SLEEP={'goodbye','good bye','good by','goodby','bye','by','go to sleep','sleep','please go to sleep'}
""",
     """SLEEP={'goodbye','good bye','good by','goodby','bye','by','bye bye','bye-bye','see you','see you later','good night','goodnight','go to sleep','sleep','please go to sleep'}
"""),
    ("""        return Decision('unknown','fallback.unknown','I do not know that yet. You can ask about animals, space, or simple math.')
""",
     """        return Decision('unknown','fallback.unknown','I do not know that yet. You can ask for a story, a song, or a holiday question.')
"""),
])

diff = []
for name in FILES:
    old = (BASE / name).read_text(encoding='utf8').splitlines(keepends=True)
    new = (NEW / name).read_text(encoding='utf8').splitlines(keepends=True)
    diff.extend(difflib.unified_diff(old, new, fromfile='a/english/' + name, tofile='b/english/' + name, n=3))
if not diff:
    raise SystemExit('empty patch')
PATCH.write_text(''.join(diff), encoding='utf8', newline='\n')
print('wrote', PATCH, 'bytes', PATCH.stat().st_size)
