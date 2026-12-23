# -*- coding: utf-8 -*-
"""Extract 092 selection word/sentence filters (read-only) and provide E's text rules."""
import ast, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C
D0 = C.D0
S92 = os.path.join(D0, '092', 'short')

def _eval(node, env):
    try:
        return ast.literal_eval(node)
    except Exception:
        pass
    if isinstance(node, ast.Name):
        return env[node.id]
    if isinstance(node, ast.Call):
        f = node.func
        if isinstance(f, ast.Name) and f.id == 'set' and len(node.args) == 1:
            return set(_eval(node.args[0], env))
        if isinstance(f, ast.Attribute) and f.attr == 'split' and isinstance(f.value, ast.Constant):
            if node.args:
                return f.value.value.split(_eval(node.args[0], env))
            return f.value.value.split()
        if isinstance(f, ast.Name) and f.id == 're' and len(node.args) == 1:
            return re.compile(_eval(node.args[0], env))
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        return set(_eval(node.left, env)) | set(_eval(node.right, env))
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a = _eval(node.left, env); b = _eval(node.right, env)
        return a + b
    raise ValueError(ast.dump(node))

def _load_literals(path, names):
    src = open(path, encoding='utf-8').read()
    tree = ast.parse(src)
    out = {}
    def visit(node):
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, ast.Assign):
                for t in ch.targets:
                    if isinstance(t, ast.Name) and t.id in names:
                        try:
                            out[t.id] = _eval(ch.value, out)
                        except Exception:
                            pass
            if isinstance(ch, ast.FunctionDef) and ch.name == 'choose':
                for n in ch.body:
                    if isinstance(n, ast.Assign):
                        for t in n.targets:
                            if isinstance(t, ast.Name) and t.id == 'reject':
                                try:
                                    out['reject_in_choose'] = _eval(n.value.args[0], out)
                                except Exception:
                                    pass
            visit(ch)
    visit(tree)
    return out

_lit = _load_literals(os.path.join(S92, 'select92.py'), {'pref','imper','ask','finite','neg','exclude','allowed'})
_fin = _load_literals(os.path.join(S92, 'final.py'), {'bad2','unsafe'})
bad_txt = open(os.path.join(S92, 'bad.txt'), encoding='utf-8').read().strip().split('|')

PREF = set(_lit['pref']); IMPER = set(_lit['imper']); ASK = set(_lit['ask'])
FINITE = set(_lit['finite']); NEG = set(_lit['neg']); EXCLUDE = set(_lit['exclude'])
REJECT = set(_lit.get('reject_in_choose', []))
ALLOWED = set(_lit['allowed'])
BAD2 = set(_fin['bad2']); UNSAFE = set(_fin['unsafe'])
MANUAL = set(bad_txt)
LEX = C.get_lex()

FOCUS = set('sad mad happy miss angry scared afraid worried nervous upset lonely tired excited calm feel sorry love friend family help hug hurt hungry afraid cry glad love dark sleep home play mother mom dad school water food eat drink'.split())
RARE = set('sad mad happy miss scared whales whale fossil footprint stems fold wind waking'.split())
NEGATIVE = set("not never none no nothing cannot nobody neither without nowhere".split())

def tags_of(t):
    words = set(t.split())
    tl = t.lower()
    parts = []
    if RARE & words: parts.append('rare')
    if FOCUS & words: parts.append('daily_emotion')
    if (NEGATIVE & words) or "n't" in tl or ' not ' in (' '+tl+' '):
        parts.append('negative')
    return ' '.join(parts)

def sentence_basic(raw, held_text_bans):
    """Complete 2-5 word sentence format check (same base as 092). Returns normalized text or ''."""
    raw = raw.strip()
    if not re.fullmatch(r"""[a-zA-Z'’"?!. ,“”‘]+[.?!]["'’”]*$""", raw) or re.search(r"""\bMiss [A-Z]|\.\.\.|\b[A-Z]{2,}\b""", raw):
        return ''
    s = C.norm(raw)
    w = s.split()
    if not 2 <= len(w) <= 5:
        return ''
    if w[0] in ('although','because','unless','whereas','despite','during','since','but','and','or','if'):
        return ''
    if w[-1] in ('a','an','the','and','or','but','if','because','unless'):
        return ''
    return s

def choose_rule(q):
    """Replicate 092 select92.choose() rule classification (rejects fragments/editorial)."""
    t = q['text']; w = t.split(); s = set(w); raw = q['raw'].strip()
    if s & REJECT or re.search(r"\b[a-z]+-[a-z]", raw): return 'editorial'
    if t in MANUAL: return 'manual'
    if re.search(r'\b(?:said|asked|began|whispered|answered|murmured|exclaimed|called|continued|replied|ordered|remarked|interrupted|cried|inquired|shouted|repeated|sobbed|yelled|screamed|muttered|gasped|responded|pleaded|explained|warned|insisted|uttered|groaned)\b', t) and not (t.startswith(('i began to','he said he','i said i','he said you'))): return 'tag'
    if len(w) == 2 and '?' in raw and w[1] not in ('long','much','else','now','many','changed','ready','well','you','know','understand'): return 'short_question'
    if len(w) == 2 and w[0] in PREF and w[-1] in ('gents','all','enough','now','is','too','you','angry','fools','hurt','was'): return 'fragment'
    if any(x in s for x in ('hundred','indeed','therefore','whether','nevertheless','fools','mulligan','mademoiselle','jesuit','waverley')): return 'fragment'
    for sub in ('i will hurt','i angry','you not come','you i we','i blowed','is our children','he were','that you are','to morrow','it kicks his face','bin laden','the want of','on his hands','miko','a woman scorned','she was continued','i took her nothing','love me','hold your tongue','degrading','i congeal','would be a danger','never will silence','were you in a funk','are you in a funk','what ails her','what say','o i ','my ankle','the end comes','o blessed','he was always greedy','stepdaughter','writhed','your visitor gone','drowned','jesuit','heart leap','no more there are','how come you so','take sixty','just this','you may send it','you take me','who wander','you make a mistake','today is not about','leave you here','my very dear','why think of','that they be','thy fleece','it cannot be helped','what harm','fools','how i wish','my scourges'):
        if sub in t: return 'manual'
    if s - LEX or s & EXCLUDE: return 'lex'
    if w[-1] in ('but','to','of','at','with','because','in','from','your','his','their','my','our','when','which','while','as','into','for','by','than','until','whether','a','an','offered'): return 'ending'
    if w[0] in ('into','wouldst','while','since','though','of','having','after','when','upon','to','by','at','on','in','for','as','through','from') and '?' not in raw: return 'start'
    if len(w) == 2 and w[-1] in {'the','quite','any','very','right','too','it','miss','dear','little','only'} and w[0] not in IMPER: return 'short'
    # note: 092 strips leading discourse words from w; we do not alter text, just classifies later part
    w2 = w[:]
    if len(w2) >= 3 and w2[0] in ('well','no','yes','then','now','so','oh','here','please','just','indeed','perhaps','why','surely','alas','still'):
        w2 = w2[1:]
    if w2[0] in ASK and '?' in raw: return 'question'
    if w[0] in IMPER: return 'request'
    if w[0] in PREF or re.match(r"^(we|you|that|i|it|they|he|she|there|here|what|who)'(re|s|m|ve|ll|d)$", w[0]): return 'person'
    if any(x in FINITE or NEG or re.search("'(s|re|d|ll|ve|m)$", x) or len(x) > 4 and x.endswith('ed') for x in w2[1:]): return 'verb'
    if t.startswith(('good morning','good night','good evening','good afternoon','good luck','good bye','all right','of course','yes please','thank you','not yet','certainly not','no thank')): return 'social'
    return 'other'

def final_extra_bad(s):
    """Rules from 092 final.py dropped candidates."""
    w = s.split()
    if s in BAD2 or set(w) & UNSAFE: return 'final_unsafe'
    if len(w) == 2 and w[1] in ('is','was','would','can','could',"won't","isn't",'here','must',"couldn't",'it','his','there'): return 'final_short'
    if re.search(r"\b[a-z]\b", s.replace("n't", 'nt').replace("'s", 's').replace("'m", 'm')) and any(len(x) == 1 and x not in ('a','i') for x in w): return 'final_single'
    if re.search(r"^('s|twas|tis|thee|thou|oh how|truly|without)\b", s): return 'final_prefix'
    return None
