"""Build the complete draft in one pass from title-level source records."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from itertools import combinations
from pathlib import Path
import hashlib
import html
import json
import re
import unicodedata

from collect_indexes import NON_STORY, BASE, marked_text, read
from editorial_sources import MANUAL, WHOLE_WORKS, EDUCATIONAL_REFERENCES

ROOT = BASE.parents[1]
OLD = ROOT/'transition-20261117/en-library-1000'
FIRST = ROOT/'transition-20261118/en-classics-quality-001/review-001/REVIEW.json'
ACTIVE = ROOT/'production_library/user-test-011/common/catalog.json'

QUOTA = {
    '西北欧':90,'北欧':45,'东欧与北亚':40,'南欧与地中海':70,
    '东亚':125,'南亚':76,'东南亚':61,'西亚与北非':40,
    '非洲（撒哈拉以南）':100,'北美':65,'拉丁美洲':28,'大洋洲':40,
    '节日与习俗':78,'跨地区选本':81,
}

SCHOOL = {
    'PG_74897':('https://www.gutenberg.org/cache/epub/58255/pg58255-images.html','历史教师指南列为中国故事的讲述来源'),
    'PG_6145':('https://www.gutenberg.org/files/25545/25545-h/25545-h.htm','历史教师用儿童文学书目推荐的区域选本'),
    'PG_73293':('https://dev.gutenberg.org/ebooks/73293','American Book Company 历史学校读本（Eclectic Readings）'),
    'PG_28099':('https://www.gutenberg.org/files/28099/28099-h/28099-h.htm','编者原序为儿童家庭讲述与学校使用编排'),
    'PG_12814':('https://curriculum.eleducation.org/sites/default/files/g3m3u3_all-block_110317.pdf','有三年级课程采用该选集中的单篇。课程证据限 The Story of a Monkey'),
}
FAMILY_CAPS = {'Lang fairy books':105,'Jacobs fairy tales':70,'Aesop':62,'Grimm':38,'Andersen':37,
               'Philippine oral collections':58,'Wiggin and Smith':50}
REGIONS = {
    'Germany / Europe':'西北欧','Ancient Greek / Europe and Mediterranean':'南欧与地中海',
    'Eastern Slavic / Europe':'东欧与北亚','Ireland / Europe':'西北欧','Denmark / Europe':'北欧',
    'England / Europe':'西北欧','China':'东亚','Japan':'东亚','India':'南亚',
    'North America':'北美','Australia':'大洋洲','Nigeria':'非洲（撒哈拉以南）',
    'South Africa':'非洲（撒哈拉以南）','Holiday anthology':'节日与习俗',
}
FAMILIES = {'SE_GRIMM_HUNT':'Grimm','SE_AESOP_JONES':'Aesop','PG_ANDERSEN27200':'Andersen',
            'PG_JACOBS7439':'Jacobs fairy tales','PG_7128':'Jacobs fairy tales',
            'PG_62514':'Babbitt Jataka','PG_7518':'Babbitt Jataka',
            'PG_359':'Olcott','PG_5061':'Dickinson and Skinner'}

ALIASES = [
 ['The Fir Tree','The Fir-Tree'],['The Emperor’s New Clothes','Story of the Emperor’s New Clothes','The Emperor’s New Suit'],
 ['The Princess and the Pea','The Princess on the Pea','How to Tell a True Princess','The Real Princess'],
 ['Little Red Riding Hood','Little Red Cap','Little Red-Cap'],
 ['Hansel and Gretel','Hansel and Grettel','Hansel and Grethel'],['Sleeping Beauty','Briar Rose','Little Briar-Rose','The Sleeping Beauty in the Wood'],
 ['The Bremen Town Musicians','The Town Musicians of Bremen','The Travelling Musicians','The Traveling Musicians','The Bremen Town-Musicians'],
 ['The Frog Prince','The Frog King, or Iron Henry'],['Rumpelstiltskin','Rumpelstiltzkin','Rumpelstilzchen'],
 ['The Town Mouse and the Country Mouse','The Country Mouse and the City Mouse','The City Mouse and the Country Mouse','The Country Mouse and the Town Mouse'],
 ['Little Thumb','Tom Thumb','Thumbling','The History of Tom Thumb','The Travels of Tom Thumb','Hop-o’-My-Thumb','Little Thumbling'],
 ['Snow White','Snow White and the Seven Dwarfs','Little Snow White','Snowdrop','The Magic Mirror','Gold-Tree and Silver-Tree'],
 ['Cinderella','Cinderella; or, the Little Glass Slipper','Cinderella, or The Little Glass Slipper','Fair, Brown, and Trembling','Katie Woodencloak'],
 ['Jack and the Beanstalk','Jack and the Bean-Stalk'],
 ['Why Dog and Cat Are Enemies','The Golden Beetle, or, Why the Dog Hates the Cat'],
 ['The Fox and the Crow','The Fox and the Raven'],
 ['Thumbelina','Little Tiny','Tiny or Thumbelina'],['The Steadfast Tin Soldier','The Brave Tin Soldier','The Little Tin Soldier'],
 ['The Story of the Three Bears','The Three Bears','Goldilocks and the Three Bears'],
 ['The Tongue-Cut Sparrow','The Tongue-Cut Sparrow of Japan'],['The Accomplished and Lucky Tea-Kettle','The Tea-Kettle','The Miraculous Teakettle','Bunbuku Chagama'],
 ['Ali Baba and the Forty Thieves','The Forty Thieves','The History of Ali Baba, and of the Forty Robbers Killed by One Slave'],
 ['The Voyages of Sindbad the Sailor','The Seven Voyages of Sindbad the Sailor','The Second Voyage of Sindbad the Sailor'],
 ['The Ant and the Grasshopper','The Grasshopper and the Ant','The Ants and the Grasshopper'],
 ['The Nightingale','The Emperor and the Nightingale'],['Momotaro','The Story of the Son of a Peach'],
 ['The Herd Boy and the Weaving Maiden','The Star Lovers','The Cowherd and the Weaving Girl'],
 ['The Lady of the Moon','Chang’e','Chang O'],['The Ape Sun Wu Kung','Sun Wu Kung','Monkey King'],
 ['The Bamboo-Cutter and the Moon-Child','The Moon Maiden','The Princess Moonbeam','Princess Kaguya','Taketori Monogatari'],
 ['The Matsuyama Mirror','The Mirror of Matsuyama','The Mirror of Matsuyama A Story of Old Japan'],
 ['Hana-saka-jiji','The Story of the Old Man Who Made Withered Trees to Flower','The Old Man Who Made Flowers Bloom'],
 ['Urashima','The Story of Urashima Taro, the Fisher Lad','Urashima Taro','Urashima, the Fisher-Boy'],
 ['The Quarrel of the Monkey and the Crab','The Monkey and the Crab','The Crab and the Monkey','The Battle of the Monkey and the Crab'],
 ['The Angel’s Robe','The Robe of Feathers','The Feather Robe'],
 ['The Talkative Tortoise','The Turtle Who Couldn’t Stop Talking','The Talkative Turtle','The Tortoise and the Geese'],
 ['East of the Sun and West of the Moon','East o’ the Sun and West o’ the Moon','East o the Sun and West o the Moon'],
 ['The Golden Touch','King Midas','Midas'],['The Gorgon’s Head','Perseus and Medusa'],
 ['The Paradise of Children','Pandora’s Box'],['The Pomegranate-Seeds','Proserpina','Persephone and the Pomegranate'],
 ['Eros and Psyche','Cupid and Psyche','The Trials of Psyche'],['The Three Golden Apples','The Apples of the Hesperides'],
 ['The Golden Fleece','Jason and the Golden Fleece'],['The Minotaur','Theseus and the Minotaur'],
 ['The Goose-Girl','The Goose Girl'],['The Water of Life','Water of Life'],
 ['The Story of a Youth Who Set Out to Learn What Fear Was','The Story of the Youth Who Went Forth to Learn What Fear Was','Oh, If I Could But Shiver'],
 ['The Valiant Little Tailor','The Brave Little Tailor','The Brave Tailor'],
 ['The Wishing-Table, the Gold-Ass, and the Cudgel in the Sack','The Table, the Ass, and the Stick','The Table, the Donkey, and the Stick'],
 ['One Eye, Two Eyes, Three Eyes','Little One-Eye, Two-Eyes and Three-Eyes'],
 ['The Enchanted Stag','Little Brother and Little Sister'],['The Yellow Dwarf','The Yellow Dwarf and Princess All-Fair'],
 ['The Master-Maid','The Mastermaid'],['The Fair One with the Golden Locks','The Story of Pretty Goldilocks','The Fair One with Golden Locks'],
 ['The Elfin Hill','The Elfin Mound'],['Little Claus and Big Claus','Great Claus and Little Claus','The Story of Big Klaus and Little Klaus'],
 ['The Pea Blossom','Five Out of One Pod','Five Peas from a Pod','A Story from a Pea Pod'],
 ['The Bell','The Bell by Hans Christian Andersen'],['The Leap-Frog','The Jumpers'],['The Goblin and the Grocer','The Goblin at the Grocer’s'],
 ['Why the Sea Is Salt','Why the Ocean Is Salty','Why the Sea Is Salty'],
 ['The Story of Jack the Giant-Killer','The History of Jack the Giant-Killer','Jack the Giant Killer'],
 ['The Golden Bird','The Fire-Bird, the Horse of Power, and the Princess Vasilissa'],
 ['The Tsarevna Frog','The Frog-Tsarevna','The Frog Princess (Russian)'],
 ['The She-Bear','The She Bear'],['The Monkey and the Crocodile','The Crocodile and the Monkey'],
 ['The Doll in the Grass','Doll i’ the Grass'],
 ['The Wishing-Table, the Gold-Ass, and the Cudgel in the Sack','The Ass, the Table, and the Stick'],
 ['Whittington and His Cat','The History of Whittington','Dick Whittington and His Cat'],
 ['Faithful John','Trusty John'],
 ['Little Brother and Little Sister','Brother and Sister'],
 ['The Star Lovers','The Herd Boy and the Weaving Maiden','The Cowherd and the Weaver Girl'],
 ['The Story of Two Sisters Who Were Jealous of Their Younger Sister','The Golden-Haired Children'],
 ['The Elves and the Shoemaker','The Elves'],
 ['The Lion and the Jackal','The Story of Lion and Little Jackal'],
 ['The Husband of the Rat’s Daughter','The Espousal of the Rat’s Daughter','The Rat’s Wedding'],
]

# Primarily identity aliases, not thematic similarity. A few overly broad
# traditions (e.g. frog bride) are left for the editorial collision queue.

def key(s):
    s = unicodedata.normalize('NFKD', s.casefold()).encode('ascii','ignore').decode()
    s = s.replace('&',' and ').replace("'",'')
    words = re.findall('[a-z0-9]+',s)
    if words[:1] in (['the'],['a'],['an']):
        words=words[1:]
    return ' '.join(words)


def unframe(s):
    return re.sub(r'^(?:the )?(?:story|tale|history|adventures|legend) of (?:the )?', '',key(s))


def alias_map():
    # Merge intersecting alias sets so choosing a variant cannot re-open a
    # canonical key already occupied by the baseline.
    groups=[]
    for group in ALIASES:
        siblings = {v for t in group for v in (key(t),unframe(t))}
        overlaps = [g for g in groups if g & siblings]
        for g in overlaps:
            groups.remove(g)
            siblings.update(g)
        groups.append(siblings)
    return {k:min(group) for group in groups for k in group}


ALIAS_KEY = alias_map()


def identity(s):
    return ALIAS_KEY.get(key(s),ALIAS_KEY.get(unframe(s),unframe(s)))


def ld(p):
    return json.loads(p.read_text(encoding='utf8'))


def wr(p,value):
    p.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def flags(t):
    return (bool(NON_STORY.search(t)) or
            bool(re.search(r'\b(?:another|second|third|fourth|first|1st|2nd|3rd|4th) version\b|'
                           r'^(?:tale|evening|story|part|plate)\s+[0-9ivxlc]+$|'
                           r'^hero tales and drolls$|^fables and animal stories$|^problem stories$|'
                           r'^.?just.so.? stories$|^addenda and corrigenda$|^diffusion$|^norse popular tales$|'
                           r'^how footbinding started$|'
                           r'\bpart [ivx]+$|\bproverb\b|^the return of the little boy man$|'
                           r'^(?:the story of (?:the )?(?:first|second|third) (?:calender|old man))',
                           t,re.I)))


# The relationship of these versions needs more than the available ToC.
# Put them in the editorial queue, not in the 1,000 identities.
HOLD_VARIANTS = {
    ('PG_58900', 'is the bat a bird or a beast'): 'compare the Aesop fable The Birds, the Beasts, and the Bat',
    ('PG_64807', 'cinder youth'): 'compare existing Cinderella before counting it as a distinct work',
}


def old_row(r):
    src=r.get('source_id') or 'PG_'+str(r['book_id'])
    reg=REGIONS[r['region']]
    coll=r['collection']
    editor=r['author']
    if src=='PG_5061': editor='Asa Don Dickinson and Ada M. Skinner'
    if src=='PG_4018' and ('EMPRESS JOKWA' in r['title'] or 'SHINANSHA' in r['title']):
        reg='东亚'
    return {'title':r['title'],'original_title':r.get('original_title'),'source_key':src,'source_title':coll,
            'editor_or_author':editor,'translator':r.get('translator'),
            'region':reg,'tradition_hint':('China (as designated in the source title)' if src=='PG_4018' and
             ('EMPRESS JOKWA' in r['title'] or 'SHINANSHA' in r['title']) else r['region']),
            'family':FAMILIES.get(src,src),'edition_url':r['source_catalog_url'],
            'text_url':r.get('source_text_url_ifverified'),'locator':r['source_toc_evidence'],
            'source_evidence_url':r['source_toc_evidence'].get('toc_url') or r.get('source_toc_url') or r['source_catalog_url'],
            'evidence_basis':'历史英文选本有独立具名目录条目',
            'holiday':r['source_toc_evidence'].get('anthology_holiday_heading') or ('Christmas' if src=='PG_5061' else None),
            'existing_cached_source_path':r.get('existing_cached_source_path') or r['source_toc_evidence'].get('local_source'),
            'old_id':r.get('id')}


def new_row(x,r):
    out={'title':r['title'],'source_key':x['source_key'],'source_title':x['collection'],
         'editor_or_author':x['editor'],'region':r.get('region',x['region']),'family':x['family'],
         'edition_url':x['catalog_url'],'text_url':r.get('story_url'),
         'source_evidence_url':x.get('catalog_metadata_url',x['catalog_url']),
         'locator':r.get('source_locator') or r['title'],'evidence_basis':'历史选编本目录具名收录'}
    if x['family']=='Lang fairy books':
        out['tradition_hint']='跨地区原典选集，单篇故事源地按版本注释核对'
    return out


def get_education():
    good=[]
    errors=[]
    for ident,(url,slug,desc) in EDUCATIONAL_REFERENCES.items():
        mirror=f'https://raw.githubusercontent.com/GITenberg/{slug}_{ident}/master/{ident}-h/{ident}-h.htm'
        try:
            raw=read(mirror)
            html_text=raw.decode('utf8','replace')
            html_text=re.sub(r'<(?:head|style|script)\b[^>]*>.*?</(?:head|style|script)>',' ',html_text,flags=re.S|re.I)
            words=' '+key(marked_text(re.sub('><','> <',html_text)))+' '
            good.append((url,desc,words,hashlib.sha256(raw).hexdigest()))
        except Exception as exc:
            errors.append({'id':ident,'url':url,'error':str(exc)})
    return good, errors


def main():
    baseline = ld(ACTIVE)['stories']
    shortlist = ld(FIRST)['shortlist']
    original = ld(OLD/'selection-002/STORIES_939.json')['entries']
    old_ids = {(r['source_key'],r['title']):r['id'] for r in original}
    candidates=[]
    for part in ('europe','world'):
        for raw in ld(OLD/part/'CANDIDATES.json'):
            row=old_row(raw)
            row['old_id']=old_ids.get((row['source_key'],row['title']))
            candidates.append(row)
    source_data=ld(BASE/'INDEX_RESULTS_004.json')
    for book in source_data['sources']:
        for row in book['entries']:
            candidates.append(new_row(book,row))
    for book_id, title, editor, region, family, url, text in MANUAL:
        bk={'source_key':f'PG_{book_id}','collection':title,'editor':editor,'region':region,
            'family':family,'catalog_url':url}
        candidates.extend(new_row(bk,{'title':t,'story_url':None}) for t in text.split('|'))
    for book_id,title,author,region,url in WHOLE_WORKS:
        bk={'source_key':f'PG_{book_id}','collection':title,'editor':author,
            'region':region,'family':author,'catalog_url':url}
        row=new_row(bk,{'title':title,'story_url':url,'source_locator':'entire work'})
        row['named_evidence']=[{'url':url,'basis':'具名儿童文学经典的独立出版版本'}]
        row['complete_book']=True
        candidates.append(row)
    # Retain the named evidence of the previous editorial review.
    for r in shortlist:
        source=r.get('proposed_text_version')
        if source:
            row=old_row(source)
        else:
            link = next((p for p in candidates if p['family']=='Lang fairy books'
                          and identity(p['title'])==identity(r['title'])),None)
            if not link:
                raise ValueError(f'No confirmed Lang version for {r["title"]}')
            row=dict(link)
        row['named_evidence']=[{'url':r['selection_evidence'],'basis':r['evidence_type']}]
        row['seed']=True
        row['identity_review']=r['work_identity']
        candidates.append(row)
    # These are independent editorial, bibliographic or classroom pointers.
    manual_evidence={
        identity('The Mirror of Matsuyama'):[('https://dev.gutenberg.org/cache/epub/25545/pg25545-images.html','教师选本单篇收录')],
        identity('The Tiger, the Brahman, and the Jackal'):[('https://www.gutenberg.org/cache/epub/5957/pg5957-images.html','讲述选本收录')],
        identity('The Story of a Monkey'):[('https://curriculum.eleducation.org/sites/default/files/g3m3u3_all-block_110317.pdf','三年级教师课程收录')],
    }
    education, edu_fail=get_education()
    by_work=defaultdict(list)
    base_keys=set()
    for s in baseline:
        base_keys.update(identity(t) for t in (s['title'],s.get('printed_title',''),s.get('call_name',''),*s['aliases']) if t)
    base_keys.update(('first voyage of sindbad','second voyage of sindbad','third voyage of sindbad',
                      'fourth voyage of sindbad','fifth voyage of sindbad','sixth voyage of sindbad','seventh voyage of sindbad'))
    rejects=[]
    for row in candidates:
        t=row['title']
        locs=(identity(t),identity(row.get('original_title') or t))
        row['work_key']=locs[0]
        if (len(locs[0])<3 or flags(t) or set(locs)&base_keys or '\ufffd' in t or
            re.match(r'^(?:Tale|Story|Part)\s+\d+',t,re.I) or
            re.search(r'\b(?:sinbad|sindbad)\b',t,re.I) or
            row.get('old_id') in ('S244','S232') or (row['source_key'],key(t)) in HOLD_VARIANTS):
            rejects.append({'title':t,'source':row['source_key'],'reason':'baseline work, retelling, subsection, or non-story'})
            continue
        by_work[locs[0]].append(row)
    for variants in by_work.values():
        for row in variants:
            names=row.setdefault('named_evidence',[])
            k=key(row['title'])
            if len(k)>=12 and len(k.split())>=3:
                for url,desc,words,_ in education:
                    if f' {k} ' in words:
                        names.append({'url':url,'basis':desc+'有具名条目或提及'})
            for proof,basis in manual_evidence.get(row['work_key'],[]):
                names.append({'url':proof,'basis':basis})
            if row['source_key'] in SCHOOL and (row['source_key']!='PG_12814' or 'story of a monkey' in row['title'].lower()):
                url,basis=SCHOOL[row['source_key']]
                names.append({'url':url,'basis':basis})
            # Multiple editions: prefer a different curator for an independent pointer.
            others={v['edition_url'] for v in variants if v['family']!=row['family']}
            if others and len(row['work_key'])>=12:
                alt=sorted(others)[0]
                names.append({'url':alt,'basis':'另一个编者的选本有同名条目，采用前比对情节'})
            row['named_evidence'] = list({(x['url'],x['basis']):x for x in names}.values())
            row['selection_score'] = 100*bool(row.get('seed')) + 5*len(row['named_evidence'])

    # Keep the stronger witness and a specific named edition. Alternative
    # versions remain as evidence, never as independent IDs.
    ranked = sorted((r for vals in by_work.values() for r in vals),
                    key=lambda r:(not bool(r.get('seed')),
                                  r.get('holiday') not in ('HALLOWEEN','CHRISTMAS DAY','Christmas'),
                                  -r['selection_score'],not bool(r.get('complete_book')),
                                  not bool(r['text_url']),r['source_key'],key(r['title'])))
    used=set(base_keys)
    sources=Counter()
    families=Counter()
    groups=Counter()
    chosen=[]
    held=[]
    def accept(r, relaxed=False):
        raw_keys={r['work_key'], identity(r.get('original_title') or r['title'])}
        if raw_keys&used:
            return False
        cap={'PG_359':48, 'PG_34655':25, 'PG_38339':25, 'PG_58900':20, 'PG_66923':24}.get(
            r['source_key'], 62 if r['family']=='Aesop' else 37)
        if sources[r['source_key']]>=cap or families[r['family']]>=FAMILY_CAPS.get(r['family'],62):
            return False
        if not relaxed and groups[r['region']]>=QUOTA[r['region']]:
            return False
        chosen.append(r)
        sources[r['source_key']]+=1
        families[r['family']]+=1
        groups[r['region']]+=1
        used.update(raw_keys)
        return True
    # Preserve variety before drawing a second tranche from a single book.
    second=[]
    for r in ranked:
        if r['region']=='拉丁美洲' and sources[r['source_key']]>=12:
            second.append(r)
            continue
        if not accept(r):
            held.append(r)
    held.extend(second)
    assert set(QUOTA).issuperset(groups)
    print('Before spillover:',len(chosen),dict(groups),flush=True)
    for r in sorted(held,key=lambda x:(-x['selection_score'],groups[x['region']],x['source_key'],x['work_key'])):
        if len(chosen)>=939:
            break
        if groups[r['region']]<=QUOTA[r['region']]+15:
            accept(r,relaxed=True)
    if len(chosen)!=939:
        raise ValueError(f'Distinct titles selected={len(chosen)}, {groups}')
    assert len({r['work_key'] for r in chosen})==939
    print('Selected:',dict(groups),flush=True)
    build_output(baseline,chosen,by_work,groups,sources,families,education,edu_fail,rejects)


def build_output(baseline,chosen,by_work,groups,sources,families,education,edu_fail,rejects):
    out=BASE/'catalog-1000-final'
    out.mkdir(exist_ok=False)
    chosen.sort(key=lambda r:(r['region'],r['source_key'],key(r['title'])))
    fixed=[]
    for v in baseline:
        fixed.append({'id':v['story_id'],'title':v['title'],'status':'现役版本','source_title':None,
                      'work_key':identity(v['title']),'download':False,'existing_card_entry':v})
    result=[]
    for i,r in enumerate(chosen,62):
        v=dict(r,id=f'S{i:03d}',download=True,status='选编待取正文',language='English')
        v['alternate_edition_witnesses']=sorted({x['edition_url'] for x in by_work[r['work_key']]
                                               if x['edition_url']!=v['edition_url']})
        if not v['named_evidence']:
            v['named_evidence']=[{'url':v['source_evidence_url'],'basis':v['evidence_basis']}]
            v['evidence_level']='具名选本'
        else:
            v['evidence_level']='额外单篇或选本依据'
        v.pop('selection_score',None)
        result.append(v)
    assert [v['id'] for v in fixed+result]==[f'S{i:03d}' for i in range(1,1001)]
    # Title similarity is an aid, not an automatic decision that similar
    # motifs are the same work. Give the extractor a specific cross-file queue.
    word_index=defaultdict(list)
    for v in fixed+result:
        for word in set(v['work_key'].split()):
            if len(word)>=4:
                word_index[word].append(v)
    examined=set()
    collisions=[]
    for rows in word_index.values():
        if len(rows)>50:
            continue
        for a,b in combinations(rows,2):
            ids=tuple(sorted((a['id'],b['id'])))
            if ids in examined or not (a['download'] or b['download']):
                continue
            examined.add(ids)
            x,y=a['work_key'],b['work_key']
            if min(len(x),len(y))<8 or min(len(x),len(y))<.68*max(len(x),len(y)):
                continue
            if x==y or SequenceMatcher(None,x,y,autojunk=False).ratio()>=.85:
                collisions.append({'a':a['id'],'b':b['id'],'title_a':a['title'],'title_b':b['title']})
    groups_out=defaultdict(list)
    for v in result:
        groups_out[v['source_key']].append(v['id'])
    batches=[{'group':i+1,'count':0,'sources':[]} for i in range(6)]
    for source, ids in sorted(groups_out.items(),key=lambda x:(-len(x[1]),x[0])):
        m=min(batches,key=lambda b:b['count'])
        m['sources'].append({'source_key':source,'ids':ids})
        m['count']+=len(ids)
    wr(out/'CATALOG_1000.json',{'total':1000,'existing':61,'to_download':939,'entries':fixed+result})
    wr(out/'DOWNLOAD_939.json',{'count':939,'entries':result})
    reserved=[]
    occupied={v['work_key'] for v in fixed+result}
    ranked=sorted((r for variants in by_work.values() for r in variants),
                  key=lambda r:(-r['selection_score'],r['source_key'],key(r['title'])))
    for row in ranked:
        if row['work_key'] in occupied:
            continue
        if row['family']=='Aesop':
            continue
        occupied.add(row['work_key'])
        candidate={k:v for k,v in row.items() if k!='selection_score'}
        if not candidate['named_evidence']:
            candidate['named_evidence']=[{'url':row['source_evidence_url'],'basis':row['evidence_basis']}]
        reserved.append(candidate)
        if len(reserved)==45:
            break
    wr(out/'EDITORIAL_RESERVE.json',{'outside_total':True,'not_in_download_queue':True,'entries':reserved})
    wr(out/'SOURCE_BATCHES.json',{'groups':batches})
    wr(out/'DEDUPE_REVIEW.json',{'near_title_pairs':collisions,'aliases':ALIASES,
         'same_story_groups_excluded':['S244/S372 bamboo cutter','S232/S376 Matsuyama mirror'],
         'unresolved_variants_held_out':[{'edition':k[0],'title_key':k[1],'review':v} for k,v in HOLD_VARIANTS.items()],
         'excluded_candidate_rows':rejects,'all_new_work_keys_unique':True,'body_review_pending':True})
    stats={'new':len(result),'existing':len(fixed),'edition_count':len(sources),'by_region':dict(groups),
        'by_source':dict(sources),'top_families':families.most_common(12),
        'quality_evidence':dict(Counter(r['evidence_level'] for r in result)),
        'named_evidence_seeds_retained':sum(bool(r.get('seed')) for r in result),
        'holiday_entries':sum(bool(r.get('holiday')) for r in result),
        'education_indexes':[{'url':x[0],'name':x[1],'sha256':x[3]} for x in education],
        'education_index_failures':edu_fail,
        'near_title_pairs':len(collisions), 'texts_downloaded':0}
    wr(out/'RESULT.json',stats)
    lines=['# 千篇世界经典故事总表','','含61篇现役故事和939篇增选。新增条目的链接分别通向拟取的英文版本和选篇依据。','']
    lines+=['## 现役61篇','','|编号|作品|','|---|---|']
    lines += [f"|{r['id']}|{r['title']}|" for r in fixed]
    last=None
    def safe(s):
        return (s or '').replace('|','｜').replace('\n',' ')
    for r in result:
        if r['region']!=last:
            last=r['region']
            lines+=['',f'## {last}（{groups[last]}篇）','','|编号|作品|英文版本|选编依据|','|---|---|---|---|']
        e=r['named_evidence'][0]
        lines.append(f"|{r['id']}|{safe(r['title'])}|[{safe(r['source_title'])}]({r['text_url'] or r['edition_url']})|[{safe(e['basis'])}]({e['url']})|")
    (out/'1000篇故事总清单.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    print(json.dumps(stats,ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':
    main()
