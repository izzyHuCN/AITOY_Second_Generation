"""All61 text stories, compiled pronunciation, shared assets and holiday replies.
Run with the isolated content-tools Python; none of its build deps ship to S3.
"""
from pathlib import Path
import sys,os
for key in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[key]='1'
import json,re,hashlib,shutil,ctypes as C,time
import numpy as np
ROOT=Path(__file__).resolve().parents[2];BASE=Path(__file__).resolve().parent
sys.path[:0]=[str(BASE),str(ROOT/'english')]
import compile_library as core
from repair_capacity import boundaries
from holiday_dialogue import FALLBACKS,HOLIDAY_LABELS
from holiday_cards import COMPILED_ENGINE_ABI,VOICE,validate_card
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    resume='--resume-unpublished' in sys.argv
    if (BASE/'FROZEN.json').exists():raise RuntimeError('Candidate already frozen;build a new version')
    out=ROOT/'production_library/user-test-005';out.mkdir(exist_ok=resume);common=out/'common';common.mkdir(exist_ok=resume)
    previous=ROOT/'production_library/user-test-004'
    previous_aliases={x['story_id']:x['aliases'] for x in json.loads((previous/'common/catalog.json').read_text())['stories']}
    for name in ['qa','system','music']:shutil.copytree(previous/'common'/name,common/name,dirs_exist_ok=resume)
    (common/'stories').mkdir(exist_ok=resume);(common/'sources').mkdir(exist_ok=resume);catalog=[];summaries=[]
    source_review=json.loads((BASE/'CODEX_SOURCE_BOUNDARY_REVIEW.json').read_text())['results'];assert len(source_review)==61 and all(x['every_body_line_found_in_order_within_source_bounds'] for x in source_review)
    for folder in sorted((BASE/'final-stories').glob('S*')):
        doc=json.loads((folder/'segments.json').read_text());assert not doc['failures'] and doc['full_normalized_text_coverage'];ident=doc['id'];row=doc['source_metadata'];text=common/'stories'/(ident+'.txt');shutil.copyfile(folder/'text.txt',text)
        stream=common/'stories'/(ident+'.segments.jsonl');offsets=[];digests=[]
        with stream.open('wb') as f:
            for segment in doc['segments']:
                record={k:segment[k] for k in ['number','text','source_start','source_end','sha256','pause_ms','phoneme_ids','phoneme_text_sha256','phoneme_profile','samples','PCM_sha256']}
                raw=(json.dumps(record,ensure_ascii=False,separators=(',',':'))+'\n').encode();assert len(raw)<=16384;offsets.append(f.tell());digests.append(hashlib.sha256(raw).hexdigest());f.write(raw)
        index=common/'stories'/(ident+'.index.json');index_data={'segments_format':'jsonl-v1','segments_file':stream.relative_to(out).as_posix(),'segment_offsets':offsets,'segment_record_sha256':digests,'total_audio_seconds':doc['native_seconds'],'source_sha256':sha(text),'voice_id':VOICE,'phoneme_profile':'pinned_nano_g2p_numpy_build_v1','original_source_body_sha256':row['story_text_sha256'],'layout_only_omissions':doc.get('layout_only_omissions',[]),'normalization_edits':doc['normalization_edits'],'all_narrative_words_and_digits_preserved':True,'whole_story_PCM_stored':False};index.write_text(json.dumps(index_data,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8');assert index.stat().st_size<=1048576
        title=row['requested_title'];aliases={title.lower(),row['original_title'].strip().lower()}
        aliases.update(previous_aliases.get(ident,[]))
        aliases.update({'the ugly duckling','ugly duckling'} if ident=='S007' else [])
        tags=['christmas'] if ident in ('S001','S002','S003','S004','S005') else ['halloween'] if ident=='S006' else []
        catalog.append({'story_id':ident,'title':title,'holiday':'general','holiday_tags':tags,'holiday_tag_basis':'seasonal/thematic curation;not assertion of story event date','aliases':sorted(aliases),'text':text.relative_to(out).as_posix(),'segments':index.relative_to(out).as_posix(),'duration_seconds':doc['native_seconds'],'author':row['author'],'printed_title':row['original_title'],'translator':row.get('translator','unknown'),'source_body_sha256':row['story_text_sha256'],'source_reference':str(row['source_path']),'source_version_selected_for':'adult_private_technical_listening;not_final_child_or_commercial_approval','human_editorial_and_listening':'pending'})
        summaries.append({'id':ident,'title':title,'segments':len(doc['segments']),'native_seconds':doc['native_seconds'],'full_text_coverage':True})
        # Retain each source's original PG licence; no invented translator.
        source=Path(row['source_path']);licence=common/'sources'/(source.stem+'-LICENSE.txt')
        if not licence.exists():
            raw=source.read_text(encoding='utf-8-sig');marker=re.search(r'\*\*\*\s*END OF',raw,re.I)
            if marker:licence.write_text(raw[marker.start():],encoding='utf8')
    assert len(catalog)==61
    (common/'catalog.json').write_text(json.dumps({'stories':catalog,'voice_id':VOICE,'engine_abi':COMPILED_ENGINE_ABI,'content_version':'EN-USER-TEST-005','usage':'private_engineering_sample'},ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    (common/'sources/STORY_PROVENANCE.json').write_text(json.dumps({'extraction_receipt':'EN-CLASSICS-COMPLETION-003','source_boundaries_reviewed':source_review,'runtime_audio_generated_on_device':True,'S051_version':'Redesdale/Mitford PG13015 selected for test','S052_version':'complete short Wrigley chapbook PG37679 selected;author unknown','S061_identity':'Kwung-Lun/Tai-San;not YuGong'},ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    # Three real files already on disk; none of the78 absent tracks is fabricated.
    m055=common/'music/M055.mp3';shutil.copyfile(ROOT/'production_library/prototype-assets/music/M055-artist-cc-by-sa.mp3',m055)
    p=common/'music/SCORES_AND_SOURCES.json';tracks=json.loads(p.read_text());tracks.append({'music_id':'M055','title':'1 (adult engineering sample;explicit lyrics)','artist':'aesthetics across the color line','file':'common/music/M055.mp3','duration_seconds':170.57141666666667,'sha256':sha(m055),'acquisition_basis':'artist_CC_BY_SA4.0','source_reference':'https://aatcl.bandcamp.com/album/ep','child_listening_approval':'hold_known_explicit_lyrics','commercial_distribution_review':'pending_separate'});p.write_text(json.dumps(tracks,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    p=common/'music/CREDITS.json';credits=json.loads(p.read_text());credits.append({'id':'M055','artist':'aesthetics across the color line','title':'1','source':'https://aatcl.bandcamp.com/album/ep','license':'https://creativecommons.org/licenses/by-sa/4.0/','file_changed':False});p.write_text(json.dumps(credits,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    dialogs={h:json.loads((BASE/'holiday-content'/(h+'.json')).read_text()) for h in ['christmas','halloween']};utterances=set()
    for d in dialogs.values():
        for g in d['groups']:
            for t in g['turns']:utterances.add(t['text'])
    for values in FALLBACKS.values():utterances.update(values)
    for item in catalog:utterances.add(item['title']+'.')
    utterances.update(['First story.','Second story.','That is the end of this short topic. You can ask about another holiday idea.','All right. What would you like to ask?','All right. You can ask for a story later.','There are no stories in this group on this card.','You have heard the other stories in this group. You can ask for a title to hear it again.','You have heard the stories in that group. Would you like a different story?','Do you mean the holiday or the story?','I can read that story. Would you like to hear it?','Use the music button to play a track. A long music press stops it.','Would you like a story? Please say yes or no.','That holiday pack is not on this card.'])
    for h,labels in HOLIDAY_LABELS.items():
        for label in labels.values():utterances.add(f'Did you mean {label}? Please say yes or no.')
        utterances.add(f'I have no {h.capitalize()} story on this card. Would you like another story?')
    for file in (common/'qa').rglob('*.txt'):utterances.add(file.read_text().strip())
    prompt_file=common/'system/talk_prompts.json';prompts=json.loads(prompt_file.read_text());utterances.update(x['text'] for x in prompts['prompts'].values())
    core.initialize();slot=np.empty(core.SLOT_SAMPLES,np.int16);prepared={};failures=[]
    import spacy
    parser=spacy.load('en_core_web_sm',exclude=['lemmatizer'])
    def compile_response(text):
        segments=[]
        def part(a,b):
            while a<b and text[a].isspace():a+=1
            while b>a and text[b-1].isspace():b-=1
            value=text[a:b]
            if not value:return
            try:
                _,tokens=core.FRONT(value);ps=''.join(core.en_chunks(tokens));missing=[t.text for t in tokens if t.phonemes is None and any(c.isalpha() for c in t.text)];drop=[c for c in ps if c not in core.DEFAULT_VOCABULARY]
                if missing or drop:raise ValueError('unresolved phonemes '+repr((missing,drop)))
                ids=[1]+[core.DEFAULT_VOCABULARY[c] for c in ps]+[2]
                if len(ids)>207 or len(value)>512:raise OverflowError('metadata capacity')
                arr=(C.c_int32*len(ids))(*ids);flag=C.c_int32(0);stats=(C.c_double*8)();rc=core.DLL.host_tts_ids_into(arr,len(ids),slot.ctypes.data_as(C.POINTER(C.c_int16)),120000,C.byref(flag),stats)
                if rc==-104:raise OverflowError('5s capacity')
                if rc or stats[4]:raise ValueError('native error/clipping '+str(rc))
                n=int(stats[0]);pause=min(100,max(0,(120000-n)//24));segments.append({'text':value,'sha256':hashlib.sha256(value.encode()).hexdigest(),'pause_ms':pause,'phoneme_ids':ids,'phoneme_text_sha256':hashlib.sha256(value.encode()).hexdigest(),'phoneme_profile':'pinned_nano_g2p_numpy_build_v1','samples':n,'PCM_sha256':hashlib.sha256(memoryview(slot).cast('B')[:n*2]).hexdigest()});return
            except OverflowError:
                points=boundaries(text,a,b)
                if not points:
                    doc=parser(value);protected=[(x.start_char,x.end_char) for x in doc.noun_chunks]+[(x.start_char,x.end_char) for x in doc.ents]
                    points=[(a+t.idx,'syntax') for t in doc if t.idx and len(value[:t.idx].split())>=2 and len(value[t.idx:].split())>=2 and not any(x<t.idx<y for x,y in protected) and t.dep_ in ('ROOT','prep','advcl','relcl','ccomp','conj','dobj')]
                if not points:raise
                cut,_=min(points,key=lambda x:abs((a+b)/2-x[0]));part(a,cut);part(cut,b)
        for a,b in core.sentence_spans(text):part(a,b)
        if re.sub(r'\s+','',''.join(x['text'] for x in segments))!=re.sub(r'\s+','',text):raise RuntimeError('response text coverage')
        return segments
    for text in sorted(utterances):
        try:prepared[text]=compile_response(text)
        except Exception as exc:failures.append({'text':text,'error':str(exc)})
    (BASE/'RESPONSE_PREFLIGHT.json').write_text(json.dumps({'utterances':len(utterances),'passed':len(prepared),'failures':failures},ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    if failures:raise RuntimeError('Response preflight failures;preserve draft and fix before shipping')
    (common/'system/compiled_responses.json').write_text(json.dumps({'profile':'pinned_nano_g2p_numpy_build_v1','utterances':prepared},ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8')
    for p in prompts['prompts'].values():p['segments']=prepared[p['text']]
    prompt_file.write_text(json.dumps(prompts,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    frontend=ROOT/'english/vendor/sanoTTS-18e26b2b365bff41d211e516b0760021451438f1/pypkg/sanotts';identities={n:sha(frontend/n) for n in ['nano_g2p.py','nano_g2p_oov.py','g2p_data/us_gold.json','g2p_data/us_silver.json','g2p_data/oov_bart_en_us.npz']}
    (common/'system/PRONUNCIATION_FORMAT.json').write_text(json.dumps({'profile':'pinned_nano_g2p_numpy_build_v1','source_commit':'18e26b2b365bff41d211e516b0760021451438f1','source_files_sha256':identities,'build_dependencies_not_on_device':['numpy neural G2P','spaCy dependency parser'],'on_device':'same quantized e12nano C acoustic+decoder inference,3fixedPCMslots','whole_story_audio_files':False,'valid_ids':'dense BOS1,internal3..61,EOS2,max207','text_sha_required':True},indent=2)+'\n')
    for name in ['NOTICE.md','LICENSE.misaki.txt']:shutil.copyfile(frontend/'g2p_data'/name,common/'sources'/('G2P-'+name))
    for h,d in dialogs.items():
        (out/h).mkdir(exist_ok=resume);(out/h/'dialogue.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf8');files=[p for p in common.rglob('*') if p.is_file()]+[out/h/'dialogue.json'];manifest={'product_id':'AIToy-English-Holiday','holiday_id':h,'locale':'en-US','voice_id':VOICE,'content_version':'EN-USER-TEST-005','engine_abi':COMPILED_ENGINE_ABI,'engine_profile':'compiled_e12_v1','usage':'private_engineering_sample','child_or_commercial_release_accepted':False,'files':{p.relative_to(out).as_posix():sha(p) for p in files}};(out/h/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    for h in dialogs:validate_card(out,h,engine_abi=COMPILED_ENGINE_ABI)
    result={'stories':len(catalog),'segments':sum(x['segments'] for x in summaries),'nominal_native_hours':sum(x['native_seconds'] for x in summaries)/3600,'music_files':len(tracks),'all81_music_complete':False,'prepared_utterances':len(prepared),'story_summaries':summaries,'actual_speaker_microphone_GUI_serial_or_flash_used':False,'human_listening_or_S3_accepted':False};(BASE/'FULL_PACK_BUILD.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8');print({k:v for k,v in result.items() if k!='story_summaries'})
if __name__=='__main__':main()
