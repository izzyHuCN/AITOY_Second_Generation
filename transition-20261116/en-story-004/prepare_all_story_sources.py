"""Prepare all61 source extraction candidates; do not claim editorial acceptance."""
from pathlib import Path
import csv,json,re,unicodedata,hashlib
ROOT=Path(__file__).resolve().parents[2];BASE=Path(__file__).resolve().parent
def norm(s):
    s=unicodedata.normalize('NFKD',s).lower();s=re.sub(r'^\s*(?:\d+|[ivxlcdm]+)[.)]\s*','',s)
    return re.sub('[^a-z0-9]','',s)
def main():
    out=BASE/'all61-source-final-candidates';out.mkdir(exist_ok=False)
    with (ROOT/'transition-20261116/en-library-002/STORIES_ALL_061.csv').open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
    with (ROOT/'production_library/review-20261116-002/STORY_CANDIDATES_061.csv').open(encoding='utf-8-sig',newline='') as f:review={x['id']:x for x in csv.DictReader(f)}
    aliases={'S009':['The Real Princess'],'S016':['The Travelling Musicians'],'S017':['The Frog-Prince'],'S022':['The Hare and the Tortoise'],'S025':['Aladdin and the Wonderful Lamp','The Story of Aladdin and the Wonderful Lamp'],'S026':['The Sleeping Beauty in the Wood'],'S027':['The Master Cat; Or, Puss in Boots','The Master Cat or Puss in Boots'],'S034':['Snowdrop'],'S040':['The Grasshopper and the Ants'],'S044':['The Story of the Three Little Pigs'],'S053':['The Seven Voyages of Sindbad the Sailor','The Story of Sindbad the Sailor']}
    aliases.update({'S010':['Momotaro, or the Story of the Son of a Peach'],'S013':['Ashputtel'],'S014':['Little Red-Cap [Little Red Riding Hood]'],'S032':['Little Tiny or Thumbelina']})
    whole={'S003','S004','S006','S030','S048','S049','S052'};results=[]
    for row in rows:
        ident=row['id'];hint=review[ident];source_id=hint['latest_hint_source'] or row['source_id']
        if ident in ('S051','S052'):
            source=ROOT/('transition-20261116/en-library-002/review-20261116/source-repair-candidates/'+('pg13015.txt' if ident=='S051' else 'pg37679.txt'))
        else:
            sources=[ROOT/f'harness/en-classics-intake-{batch}/sources/{source_id}.txt' for batch in ('002','001')];source=next((p for p in sources if p.is_file()),sources[0])
        item={'id':ident,'title':row['title'],'source_path':str(source),'source_id':source_id,'requested_author':row['author'],'category':row['category'],'candidate_only':True,'text_in_card':False,'editorial_age_native_review':'pending','boundary_method':'heading_and_next_candidate_heading;Harness_must_verify'}
        if not source.is_file():item['failure']='source_missing';results.append(item);continue
        text=source.read_text(encoding='utf-8-sig');lines=text.splitlines();item['source_sha256']=hashlib.sha256(source.read_bytes()).hexdigest()
        start_pg=next((i+1 for i,l in enumerate(lines) if re.search(r'\*\*\*\s*START OF',l,re.I)),0);end_pg=next((i for i,l in enumerate(lines) if re.search(r'\*\*\*\s*END OF',l,re.I)),len(lines))
        names=[row['title']]+[s.strip() for s in row.get('source_title_aliases','').split(';') if s.strip()]+aliases.get(ident,[])
        proposal=hint.get('actual_alias_or_source_proposal','')
        if proposal and not proposal.startswith(('PG','andersen')):names.append(proposal)
        keys={norm(s) for s in names};matches=[i for i,l in enumerate(lines) if start_pg<=i<end_pg and norm(l.strip().strip('_')) in keys]
        # A body heading often repeats a table-of-contents title; never mark
        # these heuristic ranges as final approved chapters.
        if ident in whole:start=start_pg;end=end_pg;item['boundary_method']='dedicated_book_PG_body_candidate'
        elif matches:
            start=matches[-1]+1
            def heading(i):
                l=lines[i].strip();return 5<len(l)<110 and l.isupper() and bool(re.search('[A-Z]',l)) and not re.search(r'ILLUSTRATION|GUTENBERG|COPYRIGHT|PRINTED',l) and (i==0 or not lines[i-1].strip()) and i+1<len(lines) and not lines[i+1].strip()
            end=next((i for i in range(start+2,end_pg) if heading(i)),end_pg)
        else:item.update(failure='heading_not_located',aliases_checked=names);results.append(item);continue
        body='\n'.join(lines[start:end]).strip();item.update(start_line_1based=start+1,end_line_exclusive_1based=end+1,matched_heading_lines=[i+1 for i in matches],chars=len(body),words=len(re.findall(r'[A-Za-z]+',body)))
        if len(body)<120:item['failure']='candidate_too_short_review_boundary'
        else:
            p=out/(ident+'.txt');p.write_text(body+'\n',encoding='utf8');item.update(candidate_path=str(p),candidate_sha256=hashlib.sha256(p.read_bytes()).hexdigest())
        results.append(item)
    (BASE/'ALL61_SOURCE_PLAN.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps({'requested':len(results),'candidate_files_written':sum('candidate_path' in x for x in results),'pending':[{'id':x['id'],'failure':x['failure']} for x in results if 'failure' in x],'all_candidates_not_approved':True},ensure_ascii=False))
if __name__=='__main__':main()
