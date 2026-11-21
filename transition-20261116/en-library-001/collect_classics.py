"""Frozen mechanical source intake. No audio download, product edits or acceptance."""
from pathlib import Path
import argparse,csv,hashlib,json,re,urllib.request,datetime
BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[1]
ALLOWED=ROOT/'harness/en-classics-intake-001'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read_csv(name):
    with (BASE/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def inputs():
    m=json.loads((BASE/'INPUT_FREEZE.json').read_text())
    bad=[n for n,v in m['files'].items() if not(BASE/n).is_file() or sha(BASE/n)!=v]
    if bad:raise RuntimeError('Frozen input changed: '+str(bad))
    return m
def output(path):
    p=path.resolve()
    if p!=ALLOWED.resolve():raise RuntimeError('Output outside assigned batch')
    return p
def collect(out):
    out.mkdir(parents=True,exist_ok=False);(out/'sources').mkdir();records=[]
    for row in read_csv('SOURCE_BOOKS_014.csv'):
        url=row['text_url'];record={**row,'downloaded':False}
        try:
            if not re.fullmatch(r'https://www\.gutenberg\.org/cache/epub/\d+/pg\d+\.txt',url):raise ValueError('URL outside frozen sourcepattern')
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'AITOY-classic-source-intake/1.0'}),timeout=60) as response:
                raw=response.read(int(row['max_bytes'])+1)
            if len(raw)>int(row['max_bytes']):raise RuntimeError('Source size cap exceeded')
            text=raw.decode('utf-8-sig')
            if 'PROJECT GUTENBERG' not in text.upper():raise RuntimeError('Not a Gutenberg source response')
            target=out/'sources'/(row['source_id']+'.txt');target.write_bytes(raw)
            normalize=lambda x:' '.join(re.findall(r'[a-z0-9]+',x.lower()))
            record.update(downloaded=True,file=target.relative_to(out).as_posix(),bytes=len(raw),sha256=sha(target),expected_title_text_found=normalize(row['expected_title']) in normalize(text),text_words=len(text.split()),title_header=re.findall(r'^Title:\s*(.+)$',text,re.M)[:1],author_header=re.findall(r'^Author:\s*(.+)$',text,re.M)[:2],translator_header=re.findall(r'^(?:Translator|Translated by):\s*(.+)$',text,re.M)[:2],product_accepted=False)
        except Exception as exc:record.update(error_type=type(exc).__name__,http_status=getattr(exc,'code',None),message=str(exc)[:250],product_accepted=False)
        records.append(record)
    (out/'SOURCE_RESULTS.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    storyrows=[]
    for s in read_csv('STORIES_030.csv'):
        source=next(x for x in records if x['source_id']==s['source_id']);found=False
        if source['downloaded']:
            text=(out/source['file']).read_text(encoding='utf-8-sig');norm=lambda x:' '.join(re.findall(r'[a-z0-9]+',x.lower()));found=norm(s['title']) in norm(text)
        storyrows.append({**s,'source_downloaded':source['downloaded'],'literal_title_found':found,'chapter_extracted':False,'editorial_or_rights_approved':False})
    (out/'STORY_LOCATION_HINTS.json').write_text(json.dumps(storyrows,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    fields=['id','artist','title','official_source_url','source_owner','album_or_work','release_year','recording_version','metadata_status','composition_rights','master_rights','toy_card_distribution_rights','evidence_note']
    with (out/'MUSIC_METADATA.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for r in read_csv('BGM_030.csv'):w.writerow({k:r.get(k,'pending') for k in fields}|{'official_source_url':'','metadata_status':'not_yet_located','composition_rights':'pending','master_rights':'pending','toy_card_distribution_rights':'pending'})
    (out/'STAGE_A.json').write_text(json.dumps({'downloaded':sum(x['downloaded'] for x in records),'source_count':len(records),'failures':sum(not x['downloaded'] for x in records),'next':'Harness fills only MUSIC_METADATA.csv using the task rules,then finalize;no product acceptance'},indent=2)+'\n')
def finalize(out):
    expected={r['id']:r for r in read_csv('BGM_030.csv')}
    with (out/'MUSIC_METADATA.csv').open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
    if len(rows)!=30 or {r['id'] for r in rows}!=set(expected):raise RuntimeError('Music row IDs/count changed')
    for r in rows:
        if r['artist']!=expected[r['id']]['artist'] or r['title']!=expected[r['id']]['title']:raise RuntimeError('Frozen artist/title changed')
        if r['metadata_status'] not in ('located_primary','not_found','unavailable','ambiguous'):raise RuntimeError('Metadata row not classified')
        if r['metadata_status']=='located_primary' and not r['official_source_url'].startswith('https://'):raise RuntimeError('Located row missing HTTPS evidence')
        if any(r[k]!='pending' for k in ('composition_rights','master_rights','toy_card_distribution_rights')):raise RuntimeError('Harness cannot approve rights')
    source=json.loads((out/'SOURCE_RESULTS.json').read_text());files={p.relative_to(out).as_posix():{'bytes':p.stat().st_size,'sha256':sha(p)} for p in out.rglob('*') if p.is_file() and p.name not in ('DONE.json','output-manifest.json')}
    (out/'output-manifest.json').write_text(json.dumps(files,indent=2)+'\n')
    (out/'DONE.json').write_text(json.dumps({'task':'EN-CLASSICS-INTAKE-001','status':'mechanical_complete_pending_codex_review','completed_at':datetime.datetime.now().astimezone().isoformat(),'source_downloaded':sum(x['downloaded'] for x in source),'source_total':14,'source_failures':sum(not x['downloaded'] for x in source),'music_metadata_rows':len(rows),'primary_metadata_located':sum(r['metadata_status']=='located_primary' for r in rows),'story_ratio':[6,24],'music_ratio':[6,24],'product_accepted':False,'rights_accepted':False,'audio_downloaded':False,'GUI_or_audio_or_flash':False,'input_freeze_sha256':sha(BASE/'INPUT_FREEZE.json')},indent=2)+'\n')
def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['check-inputs','collect','finalize']);p.add_argument('--out',type=Path);a=p.parse_args();inputs()
    if a.action=='check-inputs':print('Frozen input identities verified');return
    if a.out is None:p.error('--out required')
    out=output(a.out)
    if a.action=='collect':collect(out)
    else:finalize(out)
    inputs();print('Mechanical step complete; no product/rights acceptance')
if __name__=='__main__':main()
