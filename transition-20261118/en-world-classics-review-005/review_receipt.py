"""Reconcile the frozen 005 receipt and repair the single missing work."""
from collections import Counter, defaultdict
from html import unescape
from pathlib import Path
import hashlib
import json
import re
import unicodedata

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
H = ROOT / 'harness/en-world-classics-extract-005'
REQUEST = ROOT / 'transition-20261118/en-world-classics-1000'
C = REQUEST / 'catalog-1000-final'
ACTIVE = ROOT / 'production_library/user-test-011'
SOURCE = H / 'group-3/sources/PG_12814.html'
TITLE = 'The Tree with the Agate Beads'
RECEIPT_SHA = {
    'RESULTS.json': 'ae07d2f1e0ab63ccac6be5d3b93c297fd569b74c20e5b8853578c41449d2d925',
    'DONE.json': '68abb769756fae37e3718f4d8814e23caade86cb7f572d8182445e22be08668b',
    'output-manifest.json': 'cf377db0761f478ee72646b1e68d9091314416c6e31959632201bed3e0331c00',
}
OK = 'extracted_pending_editorial_review'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding='utf8'))


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


def relative(path):
    return path.relative_to(ROOT).as_posix()


def verify_input_receipts():
    for name, expected in RECEIPT_SHA.items():
        assert sha(H / name) == expected, name
    inputs = load(REQUEST / 'INPUT_FREEZE.json')['files']
    outputs = load(H / 'output-manifest.json')['files']
    assert len(inputs) == 75 and len(outputs) == 1349
    assert sum(r['bytes'] for r in outputs) == 61942451
    for base, rows in ((ROOT, inputs), (H, outputs)):
        for row in rows:
            path = (base / row['path']).resolve()
            assert path.is_relative_to(base), row['path']
            assert path.stat().st_size == row['bytes'] and sha(path) == row['sha256'], row['path']
    return outputs


def read_replacement():
    # d0e2250 is an actual h3 story, nested under the Tinguian group.
    markup = SOURCE.read_text(encoding='utf8')
    start = '<div class="div2" id="d0e2250">'
    stop = '<div class="div2" id="d0e2279">'
    assert markup.count(start) == markup.count(stop) == 1
    offset = markup.index(start)
    limit = markup.index(stop, offset)
    section = markup[offset:limit]
    assert re.findall(r'<h3\b[^>]*>(.*?)</h3>', section, re.S) == [TITLE]
    section = re.sub(r'<span class="pagenum">.*?</span>', '', section, flags=re.S)
    section = re.sub(r'<a class="noteref\b[^>]*>.*?</a>', '', section, flags=re.S)
    lines = []
    for p in re.findall(r'<p\b[^>]*>(.*?)</p>', section, re.S):
        text = unescape(re.sub(r'<[^>]+>', '', p))
        lines.append(' '.join(text.split()))
    assert lines[0] == 'Tinguian'
    body = lines[1:]
    assert len(body) == 8 and body[0].startswith('More than a hundred seasons ago')
    assert body[-1].endswith('which even to this day can be seen.')
    quote = '\n\n'.join([TITLE, *body]) + '\n'
    boundary = {
        'story_html_id':'d0e2250','next_story_html_id':'d0e2279',
        'source_first_line':markup.count('\n', 0, offset) + 1,
        'source_next_story_line':markup.count('\n', 0, limit) + 1,
        'printed_pages':'71–73','body_paragraphs':len(body),
        'removed_paratext':['tradition label (stored in metadata)', 'printed page markers','footnote anchor 81'],
    }
    return quote, boundary


def words(text):
    return tuple(re.findall(r'\w+',unicodedata.normalize('NFKC', text).casefold()))


def evaluate_bodies(rows, replacement):
    source_hashes = defaultdict(list)
    for path in H.glob('group-*/sources/**/*'):
        if path.is_file():
            source_hashes[sha(path)].append(relative(path))
    fingerprints = {}
    content = words(replacement.split('\n',1)[1])
    spans = {content[i:i+8] for i in range(len(content)-7)}
    matches = []
    finals = []
    longest = []
    flags = []
    pattern = re.compile(r'the project gutenberg (?:e-?book|license)|^https?://|\*{3}\s*(?:end|start) of|^\s*(?:table of contents|transcriber.s notes|about this book|bibliography|license|copyright|contents)\s*[:\].)]?$', re.M|re.I)
    old_catalog = load(ACTIVE / 'common/catalog.json')['stories']
    all_files = [(v['story_id'], ACTIVE / v['text']) for v in old_catalog]
    all_files += [(r['id'], H / r['body_path']) for r in rows if r['status'] == OK]
    for ident, path in all_files:
        text = path.read_text(encoding='utf-8-sig')
        digest = hashlib.sha256(' '.join(words(text)).encode('utf8')).hexdigest()
        assert digest not in fingerprints, (ident, fingerprints.get(digest))
        fingerprints[digest] = ident
        paragraphs = [line for line in text.splitlines() if line.strip()]
        # The production stories were stored without a repeated title header.
        # Harness TXT files include the source heading as the first line.
        narrative = words(' '.join(paragraphs[1:] if int(ident[1:]) > 61 else paragraphs))
        body_digest = hashlib.sha256(' '.join(narrative).encode('utf8')).hexdigest()
        assert narrative, ident
        finals.append((body_digest, ident))
        shared = len(spans.intersection(narrative[i:i+8] for i in range(len(narrative)-7)))
        if shared:
            matches.append({'id':ident,'shared_distinct_8grams':shared})
        if int(ident[1:]) > 61:
            found = pattern.search(text)
            if found:
                flags.append({'id':ident,'match':found.group().strip()})
    narrative_seen = {}
    for digest, ident in finals:
        assert digest not in narrative_seen, (ident,narrative_seen.get(digest))
        narrative_seen[digest] = ident
    assert hashlib.sha256(' '.join(content).encode('utf8')).hexdigest() not in narrative_seen
    assert not matches or max(v['shared_distinct_8grams'] for v in matches)<len(spans)/10
    volume = Counter()
    for row in rows:
        assert row['review_status']=='draft' and not row['reviewer'] and not row['reviewed_at'], row['id']
        if row['status'] != OK:
            continue
        assert row['source_sha256'] in source_hashes, row['id']
        original = H / row['body_path']
        assert sha(original) == row['body_sha256'] and original.stat().st_size == row['bytes'], row['id']
        longest.append({'id':row['id'],'title':row['title'],'words':row['words']})
        volume['bytes']+=row['bytes']
        volume['words']+=row['words']
    assert volume == Counter(bytes=9648327,words=1803211)
    return {
        'stories_compared_before_replacement':len(all_files),
        'exact_normalized_whole_files_duplicates':0,
        'exact_normalized_title_removed_duplicates':0,
        'all_successful_source_hashes_found_in_archive':True,
        'replacement_title_removed_8gram_matches':matches,
        'max_shared_replacement_8grams':max((r['shared_distinct_8grams'] for r in matches), default=0),
        'replacement_distinct_8grams':len(spans),
        'batch_paratext_scan_hits':flags,
        'largest_drafts':sorted(longest,key=lambda r: -r['words'])[:8],
        'incoming_bytes':volume['bytes'],'incoming_words_from_receipts':volume['words'],
    }


def main():
    verify_input_receipts()
    results = load(H / 'RESULTS.json')['entries']
    assert len(results) == 939 and Counter(r['status'] for r in results)=={OK:938,'boundary_unresolved':1}
    missing = next(r for r in results if r['status']=='boundary_unresolved')
    assert missing['id']=='S197' and missing['title']=='The Christianized Tribes'
    assert sha(SOURCE)==missing['source_sha256']
    markup=SOURCE.read_text(encoding='utf8')
    assert re.search(r'<h2\b[^>]*>Christianized Tribes</h2>',markup)
    reserve = load(C / 'EDITORIAL_RESERVE.json')['entries']
    chosen = next(r for r in reserve if r['title']==TITLE and r['source_key']=='PG_12814')
    original = load(C / 'CATALOG_1000.json')['entries']
    assert chosen['work_key'] not in {r['work_key'] for r in original}
    body, boundary = read_replacement()
    scan = evaluate_bodies(results,body)
    out = BASE / 'review-001'
    out.mkdir(exist_ok=False)
    replacement_path = out / 'S197.txt'
    replacement_path.write_bytes(body.encode('utf8'))
    replacement = {
        'id':'S197','title':TITLE,'tradition':'Tinguian, Philippines',
        'editor':'Mabel Cook Cole','edition':'Philippine Folk Tales (A.C. McClurg, 1916), Project Gutenberg 12814',
        'source_url':missing['source_url'],'source_sha256':sha(SOURCE),'source_path':relative(SOURCE),
        'source_locator':'d0e2250','boundary':boundary,'status':OK,'review_status':'draft',
        'reviewer':'','reviewed_at':'','body_relpath_from_second_generation':relative(replacement_path),
        'body_sha256':sha(replacement_path),'bytes':replacement_path.stat().st_size,'words':len(words(body)),
        'selection_evidence':chosen['named_evidence'],
    }
    write(out / 'S197_REPLACEMENT.json', replacement)
    updated = []
    known = {r['id']:r for r in results}
    for row in original:
        item=dict(row)
        ident=row['id']
        if ident == 'S197':
            item=dict(chosen,id=ident,download=True,previous_title=missing['title'],
                      status='英文正文待编辑审查',extraction=dict(replacement))
        elif ident in known:
            receipt=dict(known[ident])
            assert receipt['status']==OK
            receipt['body_relpath_from_second_generation']=relative(H / receipt.pop('body_path'))
            item.update(extraction=receipt,status='英文正文待编辑审查')
        else:
            item['body_relpath_from_second_generation']=relative(ACTIVE/row['existing_card_entry']['text'])
        updated.append(item)
    assert len(updated)==1000 and len({r['work_key'] for r in updated})==1000
    assert sum('extraction' in r for r in updated)==939
    write(out / 'CATALOG_1000.json', {
        'total':1000,'existing':61,'new_extracted':939,
        'harness_processed':938,'local_reserve_extracted':1,
        'readme_note':'All 939 new entries require editorial, age, rights and TTS review.',
        'entries':updated,
    })
    write(out / 'CODEX_REVIEW.json', {
        'task':'EN-WORLD-CLASSICS-EXTRACT-005','original_receipt_status':'partial_pending_codex_review',
        'receipt_sha256_verified':RECEIPT_SHA, 'frozen_inputs_verified':75,'harness_output_files_verified':1349,
        'harness_outputs_and_freeze_not_modified':True,'harness_extracted':938,'replaced_directory_entry':'S197',
        'replacement_source_edition_preserves_region_and_collection':True,'draft_new_bodies':939,
        'all_catalog_bodies':1000,'card_database_or_audio_changed':False,
        'content_accepted':False,'age_accepted':False,'rights_accepted':False,'tts_accepted':False,
        'independent_review':scan,
    })
    print(json.dumps({'new_english_drafts':939,'all_catalog_bodies':1000,
                      'replacement':TITLE,'replacement_words_including_title':replacement['words'],
                      'replacement_shared_8grams_max':scan['max_shared_replacement_8grams'],
                      'paratext_hits':len(scan['batch_paratext_scan_hits'])},ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
