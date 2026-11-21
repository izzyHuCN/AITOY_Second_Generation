"""Build a shortlist with independent, title-level evidence."""
from collections import Counter
from html import unescape
from pathlib import Path
import hashlib
import json
import re
import unicodedata
from urllib.parse import urljoin
from urllib.request import Request, urlopen

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
OLD = ROOT / 'transition-20261117/en-library-1000/selection-002'
LOC = 'https://read.gov/aesop/001.html'
LANG = 'https://www.gutenberg.org/ebooks/503?msg=welcome_stranger'
GRIMM = 'https://www.loc.gov/resource/gdcmassbookdig.snowwhiteotherst00grim_0/?st=list'
ANDERSEN = 'https://www.loc.gov/item/72014971/'
JPF = 'https://classroomresources.sydney.jpf.go.jp/jpfmedia/Cultural-Note_-Japanese-folktales.pdf'


def key(title):
    text = unicodedata.normalize('NFKD', title.casefold()).encode('ascii','ignore').decode()
    text = re.sub(r'&', ' and ', text).replace("'", '')
    words = re.findall('[a-z0-9]+', text)
    return ' '.join(word for word in words if word not in ('the', 'a', 'an'))


def load(path):
    return json.loads(path.read_text(encoding='utf8'))


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2)+'\n', encoding='utf8')


def main():
    out = BASE / 'review-001'
    out.mkdir(exist_ok=False)
    old = load(OLD/'STORIES_939.json')['entries']
    reserve = load(OLD/'RESERVE.json')['entries']
    baseline = load(ROOT/'production_library/user-test-011/common/catalog.json')['stories']
    baseline_keys = {key(t) for r in baseline for t in
                     [r['title'], r.get('printed_title',''), r.get('call_name',''), *r['aliases']] if t}
    by_id = {r['id']: r for r in old}
    rows = []
    used = set(baseline_keys)
    identities = set()

    def add(title, identity, ref, basis, source, extra=None):
        aliases = {key(title)}
        if source:
            aliases.update(key(source[field]) for field in ('title','original_title') if source.get(field))
        if aliases & used or identity in identities:
            return
        used.update(aliases)
        identities.add(identity)
        item = {'screen_id':f'K{len(rows)+1:03}', 'title':title, 'work_identity':identity,
                'selection_evidence':ref, 'evidence_type':basis,
                'previous_candidate_id':source.get('id') if source else None,
                'proposed_text_version':source, 'final_age_and_version_review':'pending',
                'body_dedup_and_listening':'pending'}
        if extra:
            item.update(extra)
        rows.append(item)

    with urlopen(Request(LOC, headers={'User-Agent':'Mozilla/5.0'}), timeout=15) as response:
        page = response.read()
    anchors = re.findall(r'<a href="(\d+\.html)" style="toc">([^<]+)</a>', page.decode('utf8'))
    loc_titles = {key(unescape(label)):(unescape(label),urljoin(LOC,href)) for href,label in anchors}
    assert 130 <= len(loc_titles) <= 180
    write(out/'LOC_AESOP_INDEX.json', {'url':LOC, 'response_sha256':hashlib.sha256(page).hexdigest(),
                                     'title_links':[{'title':t,'url':u} for t,u in loc_titles.values()]})
    # Exact cross-edition title matches. Avoid treating a short title with an
    # ambiguous alternate storyline as identity evidence.
    ambiguous = {'dog and his reflection', 'two travelers', 'lion and fox', 'wolf and lamb'}
    for row in old + reserve:
        if row['source_key'] != 'SE_AESOP_JONES':
            continue
        k = key(row['title'])
        if k in loc_titles and k not in ambiguous:
            title, url = loc_titles[k]
            add(row['title'], 'aesop:'+k, url, '美国国会图书馆儿童选读本同名条目', row)

    selected = [
        ('S861','grimm-straw-coal-bean','https://www.loc.gov/resource/gdcmassbookdig.grimmsfairystori00grim_0/?st=gallery','历史初级读本收录'),
        ('S862','grimm-fisherman-wife',GRIMM,'历史英语儿童选本收录'),
        ('S876','grimm-magic-table',GRIMM,'历史英语儿童选本《The Table, the Ass, and the Stick》'),
        ('S917','grimm-hans-in-luck',GRIMM,'历史英语儿童选本收录'),
        ('S893','grimm-golden-bird','https://tile.loc.gov/storage-services/master/gdc/gdcebookspublic/20/19/45/28/04/2019452804/2019452804.pdf','英语文学出版史列入1900至1914年较流行的格林篇目'),
        ('S926','grimm-king-golden-mountain','https://tile.loc.gov/storage-services/master/gdc/gdcebookspublic/20/19/45/28/04/2019452804/2019452804.pdf','英语文学出版史列入1900至1914年较流行的格林篇目'),
        ('S996','grimm-snow-white-rose-red',LANG,'Andrew Lang《蓝色童话书》选编，和现役Snow White为不同故事'),
        ('S519','andersen-bell',ANDERSEN,'早期独立选集收录'),
        ('S538','andersen-elfin-hill',ANDERSEN,'早期独立选集以The Elfin Mound收录'),
        ('S589','andersen-red-shoes',ANDERSEN,'早期独立选集收录，具体版本须儿童适龄审查'),
        ('S441','alden-why-chimes','https://tile.loc.gov/storage-services/public/gdcmassbookdig/childrensparties00fitc/childrensparties00fitc.pdf','有儿童圣诞讲故事活动使用记录'),
        ('S224','japan-hanasaka',JPF,'日本国际交流基金会课堂资料列为经典民间故事'),
        ('S372','japan-bamboo-cutter','https://classroomresources.sydney.jpf.go.jp/resources/manga-taketori-monogatari/','日本国际交流基金会课堂活动，采用Ozaki旧英文来源作为文本候选'),
        ('S378','japan-monkey-crab',JPF,'日本国际交流基金会课堂资料有具名故事'),
        ('S468','india-talkative-tortoise','https://www.gutenberg.org/cache/epub/473/pg473-images.html','儿童讲故事选集有同题材条目，版本关系待核正文'),
    ]
    for ident, canonical, ref, basis in selected:
        source = by_id[ident]
        add(source['title'],canonical,ref,basis,source)
    urashima = next(r for r in reserve if r['title']=='Urashima' and r['source_key']=='PG_35853')
    add('Urashima', 'japan-urashima', JPF, '日本国际交流基金会课堂资料列为经典民间故事', urashima)
    monkey = next(r for r in reserve if key(r['title'])=='monkey and crocodile' and r['source_key']=='PG_62514')
    add(monkey['title'], 'india-monkey-crocodile', 'https://www.gutenberg.org/cache/epub/57380/pg57380-images.html',
        '独立重编本也收录该故事，拟采用儿童选读本 Jataka Tales 的Babbitt版本', monkey)
    for title, ident in [('Beauty and the Beast','p-beauty-beast'), ('East of the Sun and West of the Moon','n-east-sun'),
                         ('The White Cat','f-white-cat'), ('The Master-Maid','n-master-maid'),
                         ('Why the Sea Is Salt','n-sea-salt')]:
        add(title, ident, LANG, 'Andrew Lang《蓝色童话书》选编', None,
            {'proposed_additional_source':{'collection':'The Blue Fairy Book', 'editor':'Andrew Lang',
                                          'book_id':'503','source_catalog_url':LANG},
             'alternate_title_and_body_check':'required'})
    duplicate_review = [
        {'prefer':'S372','hold':'S244','work':'竹取物语','basis':'月姬／竹取物语异名，高度疑似同故事'},
        {'prefer':'S376','hold':'S232','work':'松山之镜','basis':'题名变体指向同一故事，正文到手后核对应片段'},
    ]
    gaps = [
        {'title':'白蛇传','evidence':'https://en.chinaculture.org/2018-08/07/content_589686.htm',
         'status':'补找英文可用版本；S860是格林同名故事'},
        {'title':'梁祝','evidence':'https://en.chinaculture.org/library/2008-01/10/content_65099_2.htm',
         'status':'补找英文可用版本'},
        {'title':'孟姜女','evidence':'https://en.chinaculture.org/library/2008-01/10/content_65099_2.htm',
         'status':'补找英文可用版本并审结局'},
    ]
    chosen = {r['previous_candidate_id'] for r in rows}
    exclusions = {r['hold'] for r in duplicate_review}
    all_rows = [{'old_id':r['id'],'title':r['title'],
                 'status':'probable_retelling_hold' if r['id'] in exclusions else
                          'named_evidence_shortlist' if r['id'] in chosen else 'quality_evidence_pending'}
                for r in old]
    assert len(all_rows)==939 and len(identities)==len(rows)
    write(out/'REVIEW.json', {'old_candidate_count':939,'shortlist_count':len(rows),
          'by_evidence':dict(Counter(r['evidence_type'] for r in rows)),
          'old_row_status':dict(Counter(r['status'] for r in all_rows)),
          'shortlist':rows, 'old_candidates':all_rows,'probable_duplicate_pairs':duplicate_review,
          'version_sourcing_gaps':gaps, 'dispatch':'paused for quality review'})
    lines=['# 名篇优先名单', '',
           f'本轮{len(rows)}篇取得了单篇层面的选编或使用依据，先进入版本和正文审查。', '',
           '|编号|篇名|依据|', '|---|---|---|']
    for r in rows:
        lines.append(f"|{r['screen_id']}|{r['title']}|[{r['evidence_type']}]({r['selection_evidence']})|")
    lines += ['', '## 已拦下的疑似重复', '',
              '- 《竹取物语》保留 Ozaki 版本作为候选，挂起另译《The Moon Maiden》。',
              '- 《松山之镜》挂起 Grace James 版本，等待与 Ozaki 版本按情节和全文对照。',
              '', '## 入库检查', '',
              '同一故事或寓言只占一个编号。用原名、常见别名、作者或传统、故事开头与结尾、主要情节及正文指纹一起判定。多语言、重述或不同译者属于同一作品时，选择一版，其他版本只作出处对照。同名异作按作者、人物和情节区分。待审核需与现有61篇复核。',
              '', '把知名度与本样品适龄性分别验收。每篇实际采用的英文版本要核对完整正文、适龄和朗读，使用证据链接只为选篇，下载按拟选正文来源。未达到证据和去重要求的篇目挂起，1000篇仍为目标。']
    (out/'名篇优先名单.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    print(len(rows),Counter(r['status'] for r in all_rows))


if __name__=='__main__':
    main()
