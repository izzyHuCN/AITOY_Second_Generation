"""Frozen002intake: verified local reuse,3bounded remote source books,metadata only."""
from pathlib import Path
import argparse,csv,hashlib,json,re,urllib.request,datetime
BASE=Path(__file__).resolve().parent;ROOT=BASE.parents[1];OUT=ROOT/'harness/en-classics-intake-002'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(name):
    with (BASE/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def frozen():
    f=json.loads((BASE/'INPUT_FREEZE.json').read_text());bad=[n for n,v in f['files'].items() if not(BASE/n).is_file() or sha(BASE/n)!=v]
    if bad:raise RuntimeError('Frozen input changed: '+str(bad))
def norm(text):return ' '.join(re.findall(r'[a-z0-9]+',text.lower()))
def expected_music():return read('BGM_ADD_044.csv')+read('MUSIC_VERSION_REPAIRS.csv')
def collect(out):
    out.mkdir(parents=True,exist_ok=False);(out/'sources').mkdir();sources=[]
    for r in read('SOURCE_PLAN.csv'):
        result={**r,'collected':False}
        try:
            if r['existing_local_path']:
                relative=r['existing_local_path']
                if not (relative.startswith('harness/en-classics-intake-001/sources/') or relative.startswith('research/classics-expansion-20261116/')):raise RuntimeError('Local source outside assigned read scope')
                path=(ROOT/relative).resolve()
                if not path.is_relative_to(ROOT) or sha(path)!=r['existing_sha256']:raise RuntimeError('Local source identity differs')
                data=path.read_bytes();origin='verified_local_copy_no_redownload'
            else:
                if not re.fullmatch(r'https://www\.gutenberg\.org/cache/epub/\d+/pg\d+\.txt',r['text_url']):raise RuntimeError('Remote URL outside frozen pattern')
                with urllib.request.urlopen(urllib.request.Request(r['text_url'],headers={'User-Agent':'AITOY-classics-expansion/1.0'}),timeout=90) as response:data=response.read(int(r['max_bytes'])+1)
                origin='new_remote_source'
            if len(data)>int(r['max_bytes']):raise RuntimeError('Source exceeds cap')
            text=data.decode('utf-8-sig')
            if 'PROJECT GUTENBERG' not in text.upper():raise RuntimeError('Unexpected source response')
            target=out/'sources'/(r['source_id']+'.txt');target.write_bytes(data)
            result.update(collected=True,file=target.relative_to(out).as_posix(),origin=origin,bytes=len(data),sha256=sha(target),expected_title_found=norm(r['expected_title']) in norm(text),title_header=re.findall(r'^Title:\s*(.+)$',text,re.M)[:1],author_header=re.findall(r'^Author:\s*(.+)$',text,re.M)[:2],translator_header=re.findall(r'^(?:Translator|Translated by):\s*(.+)$',text,re.M)[:2],product_accepted=False)
        except Exception as exc:result.update(error_type=type(exc).__name__,http_status=getattr(exc,'code',None),message=str(exc)[:240])
        sources.append(result)
    (out/'SOURCE_RESULTS.json').write_text(json.dumps(sources,ensure_ascii=False,indent=2)+'\n',encoding='utf8');lookup={s['source_id']:s for s in sources};hints=[]
    for row in read('STORIES_ADD_031.csv')+read('STORY_SOURCE_REPAIRS.csv'):
        s=lookup[row['source_id']];aliases=[row['title']]+row.get('source_title_aliases','').split(';');found=[]
        if s['collected']:
            text=(out/s['file']).read_text(encoding='utf-8-sig');found=[a for a in aliases if a and norm(a) in norm(text)]
        hints.append({**row,'source_collected':s['collected'],'literal_or_frozen_aliases_found':found,'body_chapter_extracted':False,'identity_or_editorial_or_rights_accepted':False})
    (out/'STORY_LOCATION_HINTS.json').write_text(json.dumps(hints,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    fields=['id','artist','title','canonical_title','canonical_artist_credit','official_source_url','source_owner','album_or_work','release_year','recording_version','metadata_status','composition_rights','master_rights','toy_card_distribution_rights','evidence_note']
    with (out/'MUSIC_METADATA.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for r in expected_music():w.writerow({**{k:'' for k in fields},'id':r['id'],'artist':r['artist'],'title':r['title'],'metadata_status':'not_yet_located','composition_rights':'pending','master_rights':'pending','toy_card_distribution_rights':'pending'})
    (out/'STAGE_A.json').write_text(json.dumps({'sources':len(sources),'collected':sum(s['collected'] for s in sources),'new_sources':sum(s.get('origin')=='new_remote_source' for s in sources),'reused':sum(s.get('origin')=='verified_local_copy_no_redownload' for s in sources),'new_stories':31,'old_story_repairs':2,'new_music':44,'old_music_repairs':4,'ratio_rule':'finalrough10percentholiday;no perbatch quota','acceptance':False},indent=2)+'\n')
def finalize(out):
    expected={r['id']:r for r in expected_music()}
    with (out/'MUSIC_METADATA.csv').open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
    if len(rows)!=len(expected) or {r['id'] for r in rows}!=set(expected):raise RuntimeError('Metadata IDs/count differ')
    for r in rows:
        if (r['artist'],r['title'])!=(expected[r['id']]['artist'],expected[r['id']]['title']):raise RuntimeError('Frozen request overwritten')
        if r['metadata_status'] not in ('located_primary','not_found','unavailable','ambiguous'):raise RuntimeError('Unclassified metadata')
        if r['metadata_status']=='located_primary' and not r['official_source_url'].startswith('https://'):raise RuntimeError('Missing primary evidence URL')
        if any(r[k]!='pending' for k in ['composition_rights','master_rights','toy_card_distribution_rights']):raise RuntimeError('Harness cannot accept rights')
    stage=json.loads((out/'STAGE_A.json').read_text());files={p.relative_to(out).as_posix():{'bytes':p.stat().st_size,'sha256':sha(p)} for p in out.rglob('*') if p.is_file() and p.name not in ('DONE.json','output-manifest.json')}
    (out/'output-manifest.json').write_text(json.dumps(files,indent=2)+'\n')
    (out/'DONE.json').write_text(json.dumps({'task':'EN-CLASSICS-INTAKE-002','status':'mechanical_complete_pending_codex_review','completed_at':datetime.datetime.now().astimezone().isoformat(),'stageA':stage,'metadata_rows':len(rows),'located_primary':sum(r['metadata_status']=='located_primary' for r in rows),'all_rights_pending':True,'no_audio_download':True,'GUI_audio_serial_or_flash_used':False,'product_accepted':False,'input_freeze_sha256':sha(BASE/'INPUT_FREEZE.json')},indent=2)+'\n')
def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['check-inputs','collect','finalize']);p.add_argument('--out',type=Path);a=p.parse_args();frozen()
    if a.action=='check-inputs':print('Frozen inputs verified');return
    if a.out is None or a.out.resolve()!=OUT.resolve():raise RuntimeError('Output must be assigned002directory')
    if a.action=='collect':collect(a.out.resolve())
    else:finalize(a.out.resolve())
    frozen();print('Mechanical step completed; product/rights still pending')
if __name__=='__main__':main()
