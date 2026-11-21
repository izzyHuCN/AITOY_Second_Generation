"""Read public catalog metadata and historical tables of contents."""
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from pathlib import Path
from urllib.parse import urljoin, urlparse, unquote
from urllib.request import Request, urlopen
import hashlib
import json
import re

BASE = Path(__file__).resolve().parent
WS = 'https://en.wikisource.org/wiki/'
COLORS = ['Blue','Red','Green','Yellow','Pink','Grey','Orange','Crimson','Brown','Olive','Lilac','Violet']
WIKI_BOOKS = [(f'The_{color}_Fairy_Book', 'Andrew Lang', '跨地区选本', 'Lang fairy books') for color in COLORS] + [
    ('Celtic_Fairy_Tales','Joseph Jacobs','西北欧','Jacobs fairy tales'),
    ('More_Celtic_Fairy_Tales','Joseph Jacobs','西北欧','Jacobs fairy tales'),
    ('More_English_Fairy_Tales','Joseph Jacobs','西北欧','Jacobs fairy tales'),
    ('English_Fairy_Tales','Joseph Jacobs','西北欧','Jacobs fairy tales'),
    ('Old_Peter%27s_Russian_Tales','Arthur Ransome','东欧与北亚','Ransome'),
    ('The_Russian_Garland','Robert Steele','东欧与北亚','Steele'),
    ('The_Arabian_Nights_Entertainments','Andrew Lang','西亚与北非','Lang Arabian Nights'),
    ('The_Thousand_and_One_Nights_(Lane)','Edward William Lane','西亚与北非','Arabian Nights'),
    ('A_Wonder-Book_for_Girls_and_Boys','Nathaniel Hawthorne','南欧与地中海','Hawthorne myths'),
    ('Tanglewood_Tales','Nathaniel Hawthorne','南欧与地中海','Hawthorne myths'),
    ('Fifty_Famous_Stories_Retold','James Baldwin','跨地区选本','Baldwin'),
    ('The_Stories_of_Hans_Christian_Andersen','H. C. Andersen','北欧','Andersen'),
    ('Andersen%27s_Fairy_Tales_(Craigie)','H. C. Andersen','北欧','Andersen'),
    ('Hawaiian_Folk_Tales','Thomas G. Thrum','大洋洲','Hawaiian legends'),
    ('The_Legends_and_Myths_of_Hawaii','David Kalākaua','大洋洲','Hawaiian legends'),
    ('Wigwam_Evenings','Charles and Elaine Eastman','北美','Sioux folktales'),
    ('The_Indian_Fairy_Book','Henry R. Schoolcraft','北美','North American traditions'),
    ('The_Indian_Fairy_Book_(1869)','Cornelius Mathews','北美','North American traditions'),
    ('Canadian_Fairy_Tales','Cyrus Macmillan','北美','Canadian folktales'),
    ('Canadian_Wonder_Tales','Cyrus Macmillan','北美','Canadian folktales'),
    ('More_Canadian_Wonder_Tales','Cyrus Macmillan','北美','Canadian folktales'),
    ('Popular_Tales_from_the_Norse','George Webbe Dasent','北欧','Dasent'),
]
# Book IDs were checked against original edition catalog pages. The mirrors
# supply ToCs; these aren't substitutes for selecting or downloading the text.
GIT_BOOKS = [
    (128,'The Arabian Nights Entertainments','Andrew Lang','西亚与北非','Lang Arabian Nights'),
    (12814,'Philippine Folk Tales','Mabel Cook Cole','东南亚','Philippine oral collections'),
    (8299,'Filipino Popular Tales','Dean S. Fansler','东南亚','Philippine oral collections'),
    (66923,'West African folk-tales','W. H. Barker and Cecilia Sinclair','非洲（撒哈拉以南）','West African collections'),
    (37472,'Zanzibar Tales Told by Natives of the East Coast of Africa','George W. Bateman','非洲（撒哈拉以南）','Zanzibar Tales'),
    (58900,'Where Animals Talk West African Folk Lore Tales','Robert Hamill Nassau','非洲（撒哈拉以南）','Nassau'),
    (75833,'Fairy tales from South Africa','Ethel L. McPherson','非洲（撒哈拉以南）','South Africa'),
    (56597,'The Legends and Myths of Hawaii The fables and folk-lore of a strange people','David Kalākaua','大洋洲','Hawaiian legends'),
    (66919,'Fairy Tales From Far And Near','Katharine Pyle','跨地区选本','Pyle'),
    (16693,'Stories to Tell Children','Sara Cone Bryant','跨地区选本','Bryant'),
    (14916,'Fairy Tales Every Child Should Know','Hamilton Wright Mabie','跨地区选本','Mabie'),
    (22072,'Folk-Lore and Legends North American Indian','Charles John Tibbits (ed.)','北美','North American traditions'),
    (35377,'A Wonder Book and Tanglewood Tales for Girls and Boys','Nathaniel Hawthorne','南欧与地中海','Hawthorne myths'),
    (12851,'Folk Tales from the Russian','Verra de Blumenthal','东欧与北亚','Russian fairy tales'),
    (62514,'Jataka tales','Ellen C. Babbitt','南亚','Babbitt Jataka'),
    (24714,'Fairy Tales from Brazil: How and Why Tales from Brazilian Folk-Lore','Elsie Spicer Eells','拉丁美洲','Eells Brazil'),
    (21678,'Tales of Giants from Brazil','Elsie Spicer Eells','拉丁美洲','Eells Brazil'),
    (73293,'Japanese folk stories and fairy tales','Mary F. Nixon-Roulet','东亚','Nixon-Roulet'),
    (44935,'Myths and Legends of the Mississippi Valley and the Great Lakes','Katharine Berry Judson','北美','Judson regional legends'),
    (2557,'Old Mother West Wind','Thornton W. Burgess','北美','Burgess'),
    (27085,'Rootabaga Stories','Carl Sandburg','北美','Sandburg'),
    (2781,'Just So Stories','Rudyard Kipling','跨地区选本','Kipling'),
    (40359,'The Fairy Ring','Kate Douglas Wiggin and Nora Archibald Smith','跨地区选本','Wiggin and Smith'),
    (54734,'Tales of Laughter A third fairy book','Kate Douglas Wiggin and Nora Archibald Smith','跨地区选本','Wiggin and Smith'),
    (19461,'Tales of Wonder Every Child Should Know','Kate Douglas Wiggin and Nora Archibald Smith','跨地区选本','Wiggin and Smith'),
    (28099,'Wigwam Evenings Sioux Folk Tales Retold','Charles and Elaine Eastman','北美','Sioux folktales'),
    (40682,'Lulu s Library Volume I of 3','Louisa May Alcott','北美','Alcott'),
    (6145,'Tales of the Punjab Folklore of India','Flora Annie Steel','南亚','Steel Punjab'),
]

NON_STORY = re.compile(r'^(?:illustrations?|list of|preface|introduction|notes?|appendix|bibliography|'
                      r'footnotes?|contents|title page|cover|copyright|dedication|index|chapter[ .]+[iv0-9]+$|'
                      r'after the story|foreword|advertisement|to (?:my|the) readers|frontispiece|conclusion|'
                      r'about the author|acknowledg|authors? note|translation|pronunciation)', re.I)


def marked_text(value):
    return ' '.join(unescape(re.sub('<[^>]+>', '', value)).split())


def read(url, cap=2_800_000):
    with urlopen(Request(url, headers={'User-Agent':'Mozilla/5.0 (AITOY editorial index review)'}), timeout=9) as stream:
        return stream.read(cap)


def wiki(book):
    slug, editor, region, family = book
    url = WS + slug
    raw = read(url)
    text = raw.decode('utf8', 'replace')
    rows = {}
    # An edition front page links its section pages. Use the section name,
    # rather than a possibly shortened mention or page number in the preface.
    prefix = '/wiki/' + unquote(slug).casefold() + '/'
    for href, label in re.findall(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', text, re.S | re.I):
        dest = urljoin(url, unescape(href))
        parsed = urlparse(dest)
        path = unquote(parsed.path)
        if parsed.netloc != 'en.wikisource.org' or not path.casefold().startswith(prefix):
            continue
        part = path[len(prefix):].strip('/')
        if '/' in part or parsed.fragment:
            continue
        part = part.replace('_', ' ')
        if len(part) < 3 or NON_STORY.search(part) or re.fullmatch(r'[\d ivxlc.]+',part,re.I):
            continue
        rows.setdefault(part, parsed._replace(query='', fragment='').geturl())
    return {'source_key':'WS_'+slug, 'collection':unquote(slug).replace('_',' '),
            'editor':editor, 'region':region, 'family':family, 'catalog_url':url,
            'evidence':'historic edition linked contents', 'sha256_index_response':hashlib.sha256(raw).hexdigest(),
            'entries':[{'title':t,'story_url':l} for t,l in rows.items()]}


def git(book):
    book_id, title, editor, region, family = book
    base_slug = {24714:'Fairy-Tales-from-BrazilHow-and-Why-Tales-from-Brazilian-Folk-Lore',
                 28099:'Wigwam-EveningsSioux-Folk-Tales-Retold',54734:'Tales-of-LaughterA-third-fairy-book',
                 6145:'Tales-of-the-Punjab--Folklore-of-India'}.get(book_id)
    slug = (base_slug or re.sub(r"[^A-Za-z0-9]+", '-', title).strip('-')) + f'_{book_id}'
    url = f'https://raw.githubusercontent.com/GITenberg/{slug}/master/metadata.yaml'
    raw = read(url)
    data = raw.decode('utf8')
    match = re.search(r'^tableOfContents:\s*([^\n]*(?:\n[ \t][^\n]+)*)', data, re.M)
    if match:
        line = ' '.join(match.group(1).split()).strip("'").replace("''", "'")
        entries = [{'title':x.strip(' .'), 'story_url': None} for x in re.split(r'\s+--\s+', line)
                   if x.strip(' .') and not NON_STORY.search(x.strip(' .'))]
        evidence = 'Project Gutenberg contents metadata mirrored in GITenberg'
    else:
        url = f'https://raw.githubusercontent.com/GITenberg/{slug}/master/{book_id}-h/{book_id}-h.htm'
        raw = read(url, 68000)
        data = raw.decode('utf8', 'replace')
        start = re.search(r'<h[1-6][^>]*>\s*(?:<[^>]+>\s*)*contents\.?\s*</h[1-6]>', data, re.I)
        if not start:
            raise ValueError('Contents header missing')
        contents = data[start.end():]
        # Restrict extraction to the original ToC. Variants and illustration lists are excluded.
        end = re.search(r'<h[1-6](?: [^>]+)?>', contents, re.I)
        if end:
            contents = contents[:end.start()]
        if book_id==58900:
            contents = data[start.end():min(len(data), 46000)]
        entries = []
        used = set()
        for anchor, label in re.findall(r'<a\b[^>]*href="#([^"]+)"[^>]*>(.*?)</a>',contents,re.I|re.S):
            if book_id in (66923,75833,56597) and not re.fullmatch(r'ch\d+',anchor,re.I):
                continue
            if book_id==58900 and not re.fullmatch(r't\d+\.\d+',anchor,re.I):
                continue
            if book_id==12814 and not re.fullmatch(r'd0e\d+',anchor,re.I):
                continue
            if book_id==14916:
                label=re.split(r'<span',label,maxsplit=1,flags=re.I)[0]
                if not anchor.startswith('CHAPTER_'):
                    continue
            name=marked_text(label).strip(' .')
            if (len(name)<4 or NON_STORY.search(name) or re.fullmatch(r'[\d ivxlc.]+',name,re.I)
                or re.search(r'\b(?:second|third|fourth|2nd|3rd|4th|another) version\b',name,re.I)
                or name.casefold() in used
                or name in ('Tinguian','Igorot','Mindanao','Bagobo','Bilaan','Mandaya','Moro','Christianized Tribes')):
                continue
            name=re.sub(r':\s*1st Version$', '',name)
            used.add(name.casefold())
            entries.append({'title':name, 'story_url':None,'source_locator':anchor})
        evidence = 'original edition contents links in the Project Gutenberg transcription mirror'
    return {'source_key':f'PG_{book_id}', 'collection':title,'editor':editor,
            'region':region, 'family':family,'catalog_url':f'https://www.gutenberg.org/ebooks/{book_id}',
            'catalog_metadata_url':url,'evidence':evidence,
            'sha256_index_response':hashlib.sha256(raw).hexdigest(),'entries':entries}


def main():
    out = BASE/'INDEX_RESULTS_004.json'
    errors = []
    books = []
    with ThreadPoolExecutor(max_workers=7) as pool:
        jobs = [(b, pool.submit(func, b)) for func, values in [(wiki,WIKI_BOOKS),(git,GIT_BOOKS)] for b in values]
        for query, future in jobs:
            try:
                result = future.result()
                if not result['entries']:
                    raise ValueError('No usable section links')
                books.append(result)
                print(result['source_key'], len(result['entries']), flush=True)
            except Exception as exc:
                errors.append({'query':query,'error':str(exc)})
                print('No index', query[0], exc, flush=True)
    out.write_text(json.dumps({'sources':books,'errors':errors},ensure_ascii=False,indent=2)+'\n',encoding='utf8')


if __name__ == '__main__':
    main()
