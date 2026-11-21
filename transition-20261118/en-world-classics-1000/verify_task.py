"""Frozen-input and receipt checks for EN-WORLD-CLASSICS-EXTRACT-005."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import unicodedata

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
OUT = ROOT/'harness/en-world-classics-extract-005'
LIST = BASE/'catalog-1000-final'
ACTIVE = ROOT/'production_library/user-test-011'
OK = 'extracted_pending_editorial_review'
ALLOWED = {OK, 'source_unavailable','boundary_unresolved','possible_duplicate_pending_review'}


def load(p):
    return json.loads(p.read_text(encoding='utf8'))


def file_sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check(ok, text):
    if not ok:
        raise ValueError(text)


def inside(base, value):
    path = (base/value).resolve()
    check(path.is_relative_to(base.resolve()), f'Target escaped {base}: {value}')
    return path


def check_files(base, specs):
    seen=set()
    for row in specs:
        path=inside(base,row['path'])
        check(path not in seen, f'Duplicate manifest path: {row["path"]}')
        seen.add(path)
        check(path.is_file() and path.stat().st_size==row['bytes'] and file_sha(path)==row['sha256'],
              f'Hash or size mismatch at {row["path"]}')
    return seen


def fingerprint(path):
    text = unicodedata.normalize('NFKC',path.read_text(encoding='utf-8-sig')).casefold()
    words = ' '.join(re.findall(r'\w+',text))
    check(bool(words), f'Empty story at {path}')
    return hashlib.sha256(words.encode('utf8')).hexdigest()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--results',action='store_true')
    args=parser.parse_args()
    frozen=load(BASE/'INPUT_FREEZE.json')
    checked=check_files(ROOT,frozen['files'])
    all_rows=load(LIST/'CATALOG_1000.json')['entries']
    new=load(LIST/'DOWNLOAD_939.json')['entries']
    expected={v['id'] for v in new}
    groups=load(LIST/'SOURCE_BATCHES.json')['groups']
    group_ids=[i for g in groups for v in g['sources'] for i in v['ids']]
    check(len(all_rows)==1000 and len({v['work_key'] for v in all_rows})==1000,'Total or indexed works differ')
    check(all_rows[61:]==new and len(expected)==939 and set(group_ids)==expected and len(group_ids)==939,
          'Download and grouping IDs differ')
    if not args.results:
        print(json.dumps({'frozen_files_verified':len(checked),'new':939,'total':1000}))
        return
    rows=load(OUT/'RESULTS.json')['entries']
    check(len(rows)==939 and {row['id'] for row in rows}==expected,'Result IDs differ')
    manifest=load(OUT/'output-manifest.json')['files']
    outputs=check_files(OUT,manifest)
    actual={p.resolve() for p in OUT.rglob('*') if p.is_file()} - {
        (OUT/'DONE.json').resolve(),(OUT/'output-manifest.json').resolve()}
    check(outputs==actual,'Output manifest coverage differs')
    have={}
    for row in all_rows[:61]:
        story=row['existing_card_entry']
        have[fingerprint(inside(ACTIVE,story['text']))]=row['id']
    counts=Counter()
    for row in rows:
        status=row['status']
        check(status in ALLOWED,f'Unknown status: {status}')
        counts[status]+=1
        if status != OK:
            continue
        path=inside(OUT,row['body_path'])
        check(path in outputs and path.suffix.lower()=='.txt' and file_sha(path)==row['body_sha256'],
              f'Body not verified: {row["id"]}')
        check(row['source_url'].startswith('https://') and row['edition'] and row['boundary'] and
              re.fullmatch('[a-f0-9]{64}',row['source_sha256']) and row['words']>0, f'Required evidence missing: {row["id"]}')
        mark=fingerprint(path)
        check(mark not in have,f'Exact normalized duplicate: {row["id"]} / {have.get(mark)}')
        have[mark]=row['id']
    done=load(OUT/'DONE.json')
    check(done['task_id']=='EN-WORLD-CLASSICS-EXTRACT-005' and dict(counts)==done['counts'],'DONE receipt differs')
    print(json.dumps({'frozen_files_verified':len(checked),'output_files_verified':len(outputs),
                      'result_counts':dict(counts),'normalized_duplicate_check':'passed'}))


if __name__=='__main__':
    main()
