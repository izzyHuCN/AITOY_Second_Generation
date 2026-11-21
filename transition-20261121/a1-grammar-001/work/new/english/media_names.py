"""Bounded, whole-name media selection; fuzzy matches always need confirmation.

ASR mis-spells proper names ("califonnia", "nightale", "fair tree" for "Fir Tree").
Exact aliases still play directly; everything else is scored with a character
ratio plus a sound-alike (consonant skeleton) key and can only ever *ask*, never
play on its own.  This is the EN-MATCH-015 low-confidence guard.
"""
import difflib,json,re
from router import normalize

def _phon_word(word):
    """Consonant skeleton: vowel differences and common English spellings fold."""
    word=re.sub(r'[^a-z]','',word.lower())
    if not word:return ''
    for source,target in (('ph','f'),('ck','k'),('th','t'),('sh','s'),('ch','c'),('c','k'),
                          ('q','k'),('x','ks'),('z','s'),('v','f'),('y','i'),('gh','')):
        word=word.replace(source,target)
    return word[0]+re.sub(r'[aeiou]','',word[1:])

def _phon_key(text):
    return ' '.join(_phon_word(word) for word in text.split() if _phon_word(word))

TAIL_FILLER={'me','now','please','buddy','today','then','too','again','yet','okay','ok'}

def score_title(query,alias,bare):
    """Suffix-aligned character ratio plus a sound-alike bonus.

    Only windows that end on the request's last content word may match, so
    "play a game with me" cannot collide with a song whose title ends in "me".
    Trailing polite fillers are stripped from the request first.
    """
    left=title_key(query) if bare else query
    right=title_key(alias) if bare else alias
    left_words=left.split()
    while len(left_words)>1 and left_words[-1] in TAIL_FILLER:left_words.pop()
    left=' '.join(left_words)
    right_words=right.split()
    best=difflib.SequenceMatcher(None,left,right).ratio()
    limit=min(4,len(left_words),len(right_words))
    for size in range(1,limit+1):
        window=' '.join(left_words[-size:]);tail=' '.join(right_words[-size:])
        if size==1 and len(window)<5:continue
        ratio=difflib.SequenceMatcher(None,window,tail).ratio()
        best=max(best,ratio)
        window_key,tail_key=_phon_key(window),_phon_key(tail)
        if ratio>=.5 and window_key==tail_key and len(window_key)>=3:
            best=max(best,.55+ratio*.45)
    if len(left_words)>1 and _phon_key(left)==_phon_key(right) and len(_phon_key(left))>=3:
        best=max(best,.55+difflib.SequenceMatcher(None,left,right).ratio()*.45)
    return best

FORMAT='english-media-names-v1'
YES={'yes','yes please','yeah','okay','ok','sure','correct','please do'}
NO={'no','no thanks','no thank you','not now'}
CHOICE_REPLIES={
    **{text:0 for text in ('first','the first','first one','the first one','first choice','the first choice','choice one','option one')},
    **{text:1 for text in ('second','the second','second one','the second one','second choice','the second choice','choice two','option two')}}
CARDINALS='zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
ORDINALS='zeroth first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth'.split()
TENS={20:'twenty',30:'thirty',40:'forty',50:'fifty',60:'sixty',70:'seventy',80:'eighty',90:'ninety'}
TENS_ORDINAL={20:'twentieth',30:'thirtieth',40:'fortieth',50:'fiftieth',60:'sixtieth',70:'seventieth',80:'eightieth',90:'ninetieth'}
NUMBER_VALUES={word:i for i,word in enumerate(CARDINALS)}
ORDINAL_VALUES={word:i for i,word in enumerate(ORDINALS)}
for number,word in TENS.items():
    NUMBER_VALUES[word]=number;ORDINAL_VALUES[TENS_ORDINAL[number]]=number
    for one in range(1,10):
        NUMBER_VALUES[word+' '+CARDINALS[one]]=number+one
        ORDINAL_VALUES[word+' '+ORDINALS[one]]=number+one
for number in range(100):
    suffix='th' if 10<=number%100<=20 else {1:'st',2:'nd',3:'rd'}.get(number%10,'th')
    ORDINAL_VALUES[str(number)+' '+suffix]=number

def _number_body(core):
    body=re.sub(r'^(?:(?:play|read|tell)(?: me)?|hear|listen to) ','',core)
    return re.sub(r'^the ','',body)

def _word_number(value):
    """Cardinal words for catalog requests, bounded to 1..1000."""
    if value in NUMBER_VALUES:return NUMBER_VALUES[value]
    if value=='one thousand':return 1000
    match=re.fullmatch(r'(one|two|three|four|five|six|seven|eight|nine) hundred(?: (?:and )?(.+))?',value)
    if match:
        rest=0 if match.group(2) is None else NUMBER_VALUES.get(match.group(2))
        if rest is not None and 0<=rest<100:return CARDINALS.index(match.group(1))*100+rest
    return None

def _parse_number_body(body):
    match=re.fullmatch(r'(.+) (story|song|track|music|bgm)',body)
    if match:
        value=_word_number(match.group(1))
        if value is None:value=ORDINAL_VALUES.get(match.group(1))
        if value is None and re.fullmatch(r'\d+',match.group(1)):value=int(match.group(1))
        if value is not None:return ('story' if match.group(2)=='story' else 'music',value)
    match=re.fullmatch(r'(story|song|track|music|bgm) (?:number )?(.+)',body)
    if match:
        value=_word_number(match.group(2))
        if value is None:value=ORDINAL_VALUES.get(match.group(2))
        if value is None and re.fullmatch(r'\d+',match.group(2)):value=int(match.group(2))
        if value is not None:return ('story' if match.group(1)=='story' else 'music',value)
    return None

def catalog_number(core):
    """Only complete media-number requests; a bare 'first' is a choice reply.

    'first story' is a catalog ordinal; 'one story' is not rewritten into one.
    Both fixed word numbers and digit forms use exactly the same bounds later.
    """
    return _parse_number_body(_number_body(core))

_HEAD_REPAIR={'stary':'story','starry':'story','stori':'story','trak':'track'}
_NUMBER_REPAIR={'to':'two','too':'two'}

def catalog_number_repair(core):
    """A guarded spelling repair for a damaged number request.

    Only a request head that already means story/music and a final 'to/too'
    that is the common ASR spelling of 'two' are repaired. The caller must
    still ask yes/no; this function never starts playback.
    """
    body=_number_body(core)
    original=_parse_number_body(body)
    head,sep,rest=body.partition(' ')
    fixed_head=_HEAD_REPAIR.get(head)
    if fixed_head:body=fixed_head+sep+rest
    words=body.split()
    if words and words[-1] in _NUMBER_REPAIR:words[-1]=_NUMBER_REPAIR[words[-1]]
    repaired=_parse_number_body(' '.join(words))
    if repaired is None or repaired==original:return None
    return repaired

def title_key(value):
    """Article variants are comparison keys, never replacement transcripts."""
    value=re.sub(r'^the ','',value)
    return re.sub(r' the$','',value).strip()

def bare_title_field(value):
    # Unknown complete questions/actors/commands must not be treated as titles.
    return bool(len(value)>=5 and re.fullmatch(r"[a-z0-9]+(?:[ '\-][a-z0-9]+)*",value)
        and not re.search(r"\b(then|also|but|not|never|don't|cannot|can't|said|says|pretend|imagine)\b",value)
        and not re.match(r'(?:what|who|when|where|why|how|is|are|do|does|did|can|could|would|will|i|my|he|she|we|they|our|his|her|tell|read|play|hear|listen)\b',value)
        and value not in YES|NO|set(CHOICE_REPLIES))

def conjunctions(value):
    return [(word,index) for index,word in enumerate(title_key(value).split()) if word in ('and','or')]

class MediaNames:
    def __init__(self,document,story_ids,music_ids):
        if document.get('format')!=FORMAT:raise RuntimeError('Unsupported media name format')
        rows=document.get('entries')
        if not isinstance(rows,list) or not 1<=len(rows)<=4096:raise RuntimeError('Invalid media name count')
        self.entries=[];seen=set();calls=set();self.aliases={}
        for source in rows:
            kind=source.get('kind');key=(kind,source.get('id'))
            if kind not in ('story','music') or key in seen or key[1] not in (story_ids if kind=='story' else music_ids):raise RuntimeError('Invalid media name identity')
            call=source.get('call_name')
            if not isinstance(call,str) or not call.isascii() or not normalize(call) or len(call)>180:raise RuntimeError('Invalid English media call name')
            if normalize(call) in calls:raise RuntimeError('Duplicate English media call name')
            aliases=source.get('aliases')
            if not isinstance(aliases,list) or len(aliases)>64 or any(not isinstance(a,str) or len(a)>200 for a in aliases):raise RuntimeError('Invalid media aliases')
            row=dict(source);row['aliases']=list(dict.fromkeys(normalize(a) for a in [call]+aliases if normalize(a)))
            self.entries.append(row);seen.add(key);calls.add(normalize(call))
            for alias in row['aliases']:self.aliases.setdefault(alias,[]).append(row)
        if seen!={('story',sid) for sid in story_ids}|{('music',mid) for mid in music_ids}:raise RuntimeError('Media names do not cover the whole catalog')
        self.by_id={(e['kind'],e['id']):e for e in self.entries}

    def lookup(self,n,core,allow_bare_fuzzy=False):
        """Return exact/confirm/choice/unknown_music, or None for non-media input.

        A title is matched as a complete field, including words such as 'no',
        'or' and 'stop' that can legitimately occur inside a registered title.
        Actor, quote and negation guards are applied by HolidayDialogue unless
        this entire bounded frame is an exact registered title request.
        """
        query=core;kind=None;framed=False
        direct=self.aliases.get(n)
        if direct:return self._exact(direct,n,None)
        # "track one"/"song number one" are catalog syntax.  An explicit
        # titled field such as "play the song One" still preserves the
        # registered song name, including numeric titles such as1234567.
        if catalog_number(core) is not None and not re.search(r'\bthe (?:story|song|track|music|bgm) ',core):return None
        # 'track a tin' is a damaged number request, not a title; never let it
        # fall through to fuzzy title scoring.
        if re.fullmatch(r'(?:track|song|story|music|bgm) (?:number )?\S+(?: \S+)?',core):return None
        patterns=[
          (r'(?:play|hear|listen to)(?: me)? (?:the |a )?(?:song|track|music)(?: called| named)? (.+)','music'),
          (r'(?:tell(?: me)?|read(?: me)?|hear|listen to|play(?: me)?) (?:the |a )?story(?: called| named| of)? (.+)','story'),
          (r'(?:tell(?: me)?|read(?: me)?) (.+)','story'),
          (r'(?:play(?: me)?|hear|listen to) (.+)',None)]
        for pattern,target in patterns:
            match=re.fullmatch(pattern,core)
            if match:query=match.group(1);kind=target;framed=True;break
        bare=not framed
        if bare and not (allow_bare_fuzzy and bare_title_field(core)):return None
        # Optional polite suffix is outside the complete title field.
        queries=[query]
        suffix=re.sub(r' (?:for me|now)$','',query)
        if suffix!=query:queries.append(suffix)
        for candidate in queries:
            exact=[e for e in self.aliases.get(candidate,[]) if kind is None or e['kind']==kind]
            if exact:return self._exact(exact,candidate,kind)
            # 'by <artist>' is accepted only when both fields match a row.
            if ' by ' in candidate:
                title,artist=candidate.rsplit(' by ',1)
                exact=[e for e in self.aliases.get(title,[]) if (kind is None or e['kind']==kind) and artist in [normalize(a) for a in e.get('artist_aliases',[e.get('artist','')])]]
                if exact:return self._exact(exact,candidate,kind)
        generic={'a story','the story','story','another story','a different story','a christmas story','a halloween story','christmas story','halloween story','a song','song','music','christmas music','halloween music','another song','the music','a track'}
        if query in generic or catalog_number(core) is not None:return None
        # Do not erase a second command or negation to force a nearby name.
        if re.search(r"\b(then|also|but|not|never|don't|cannot|can't|said|says|pretend|imagine)\b",query):return {'status':'compound','query':query,'kind':kind}
        if re.search(r"\b(later|tomorrow|tonight|yesterday)$",query):return {'status':'compound','query':query,'kind':kind}
        connectors=conjunctions(query)
        ranked=[]
        if len(query)>=5 or len(query.split())>=2:
            for e in self.entries:
                if kind is not None and e['kind']!=kind:continue
                aliases=[a for a in e['aliases'] if not connectors or conjunctions(a)==connectors]
                if not aliases:continue
                score=max(score_title(query,a,bare) for a in aliases)
                ranked.append((score,e))
        ranked.sort(key=lambda pair:pair[0],reverse=True)
        # Three tiers. A confident gap asks a yes/no question about one row; a
        # near tie offers the two best rows. Nothing here ever starts playback.
        if ranked and ranked[0][0]>=.85 and (len(ranked)==1 or ranked[0][0]-ranked[1][0]>=.25):
            return {'status':'confirm','entries':[ranked[0][1]],'query':query,'kind':kind,'score':ranked[0][0]}
        if ranked and ranked[0][0]>=.60 and (len(ranked)==1 or ranked[0][0]-ranked[1][0]>=.15):
            if len(ranked)>1 and ranked[0][0]-ranked[1][0]<.10:
                return {'status':'choice','entries':[ranked[0][1],ranked[1][1]],'query':query,'kind':kind,'score':ranked[0][0]}
            return {'status':'confirm','entries':[ranked[0][1]],'query':query,'kind':kind,'score':ranked[0][0]}
        if connectors:return {'status':'compound','query':query,'kind':kind}
        return {'status':'unknown_music','query':query,'kind':kind} if kind=='music' else None

    @staticmethod
    def _exact(entries,query,kind):
        return {'status':'exact' if len(entries)==1 else 'choice','entries':entries[:2],'query':query,'kind':kind}
