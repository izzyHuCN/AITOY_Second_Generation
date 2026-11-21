"""Build text+phoneme metadata with pinned upstream G2P and real bounded nano.
Nothing emits/saves whole-story PCM. Each worker owns separate C static state.
"""
from pathlib import Path
import os
for name in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[name]='1'
import re,json,hashlib,ctypes as C,time,sys,concurrent.futures,threading,unicodedata
import numpy as np
ROOT=Path(__file__).resolve().parents[2];BASE=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT/'english'),str(ROOT/'english/vendor/sanoTTS-18e26b2b365bff41d211e516b0760021451438f1/pypkg')]
from sanotts.nano_g2p import NanoG2P,en_chunks
from sanotts.nano_frontend import DEFAULT_VOCABULARY
SLOT_SAMPLES=131072
FRONT=None;DLL=None
def initialize():
    global FRONT,DLL
    FRONT=NanoG2P();DLL=C.CDLL(str(BASE/'native/babytalk_host_compiled.dll'))
    DLL.host_tts_ids_into.argtypes=[C.POINTER(C.c_int32),C.c_int,C.POINTER(C.c_int16),C.c_int,C.POINTER(C.c_int32),C.POINTER(C.c_double)]
def prepare_text(raw):
    changes=[];text=unicodedata.normalize('NFC',raw)
    for before,after in [('’',"'"),('‘',"'"),(' ',' '),('\u00ad',''),('œ','oe'),('Œ','Oe'),('…','...')]:
        n=text.count(before)
        if n:text=text.replace(before,after);changes.append({'kind':'typography','source':before,'replacement':after,'count':n})
    references=re.findall(r'\[\d+\]',text)
    if references:text=re.sub(r'\[\d+\]','',text);changes.append({'kind':'editorial_footnote_references','removed':references,'narrative_words_removed':False})
    # Source is typeset with fixed line wraps; paragraph breaks stay intact.
    text='\n\n'.join(' '.join(p.split()) for p in re.split(r'\n\s*\n',text) if p.strip())
    return text,changes
def sentence_spans(text):
    masked=text
    abbrev=r'\b(?:Mr|Mrs|Ms|Dr|St|Prof|Rev|Messrs|Esq|Jr|Sr|viz|etc)\.|\b[A-Z]\.(?=\s*[A-Z])'
    masked=re.sub(abbrev,lambda m:m.group().replace('.','\ue000'),masked)
    masked=re.sub(r'(?<=\d)\.(?=\d)','\ue000',masked)
    starts=0;spans=[]
    for m in re.finditer(r'[.!?]+["\u201d\u2019\x27]*(?=\s|$)|\n\n',masked):
        end=m.end()
        if masked[m.start():end]=='\n\n':end=m.start()
        if text[starts:end].strip():spans.append((starts,end))
        starts=m.end()
    if text[starts:].strip():spans.append((starts,len(text)))
    return spans
def cut_points(text,start,end):
    value=text[start:end];out=[]
    for m in re.finditer(r'[,;:]|[\u2014\u2013](?=\s)',value):out.append((start+m.end(),'existing_punctuation'))
    if out:return out
    # Only connectors introducing an identifiable finite clause; never slice
    # words, names, numbers or arbitrary character counts to fit the buffer.
    for m in re.finditer(r'\s+(?=(?:and|but|because|although|though|while|when|where|which|who|that|until|if|as)\s+(?:(?:he|she|it|they|we|you|i)\b|(?:the|a|an|his|her|their)\s+[a-z]+\s+(?:is|was|were|are|had|has|have|could|would|should|did|does|will|can|must)\b))',value,re.I):
        a=value[:m.start()];b=value[m.end():]
        if len(a.split())>=4 and len(b.split())>=4:out.append((start+m.start(),'finite_clause_connector'))
    return out
def compile_one(row):
    ident=row['id'];dest=BASE/'compiled-stories'/ident;dest.mkdir(parents=True,exist_ok=False);raw=Path(row['story_text_path']).read_text(encoding='utf-8-sig');text,changes=prepare_text(raw);(dest/'text.txt').write_text(text+'\n',encoding='utf8');slot=np.empty(SLOT_SAMPLES,np.int16);segments=[];failures=[];attempts=0
    def segment(start,end,why='sentence'):
        nonlocal attempts
        while start<end and text[start].isspace():start+=1
        while end>start and text[end-1].isspace():end-=1
        value=text[start:end]
        if not value:return
        attempts+=1;error=None;ps='';ids=[];stats=None
        try:
            _,tokens=FRONT(value)
            missing=[t.text for t in tokens if t.phonemes is None and any(c.isalpha() for c in t.text)]
            if missing:raise ValueError('unresolved_text_tokens:'+repr(missing))
            ps=''.join(en_chunks(tokens));dropped=[c for c in ps if c not in DEFAULT_VOCABULARY]
            if dropped:raise ValueError('unsupported_phoneme_symbols:'+repr(dropped))
            ids=[1]+[DEFAULT_VOCABULARY[c] for c in ps]+[2]
            if len(ids)>207:raise OverflowError('phonemes_over207')
            if len(value)>512:raise OverflowError('text_over512')
            if len(ids)<3:raise ValueError('no_speakable_phonemes')
            flag=C.c_int32(0);a=(C.c_int32*len(ids))(*ids);stats=(C.c_double*8)();t=time.perf_counter();code=DLL.host_tts_ids_into(a,len(ids),slot.ctypes.data_as(C.POINTER(C.c_int16)),120000,C.byref(flag),stats)
            if code==-104:raise OverflowError('native_PCM_over5s')
            if code:raise ValueError('native_error_'+str(code))
            n=int(stats[0])
            if n+2400>120000:raise OverflowError('duration_with_pause_over5s')
            if stats[4]:raise ValueError('clipped_samples_'+str(int(stats[4])))
            segments.append({'number':len(segments),'text':value,'source_start':start,'source_end':end,'sha256':hashlib.sha256(value.encode()).hexdigest(),'pause_ms':100,'phoneme_ids':ids,'phoneme_text_sha256':hashlib.sha256(value.encode()).hexdigest(),'phoneme_profile':'pinned_nano_g2p_numpy_build_v1','samples':n,'duration_s':n/24000,'prepare_ms':(time.perf_counter()-t)*1000,'clipped_samples':int(stats[4]),'PCM_sha256':hashlib.sha256(memoryview(slot).cast('B')[:n*2]).hexdigest(),'native_engine':'same_e12nano_front_decoder_fixed_gain','cut_basis':why})
            return
        except Exception as exc:error=str(exc);capacity=isinstance(exc,OverflowError)
        if capacity:
            cuts=cut_points(text,start,end)
            if cuts:
                point,basis=min(cuts,key=lambda x:abs((start+end)/2-x[0]))
                if start<point<end:segment(start,point,basis);segment(point,end,basis);return
        failures.append({'source_start':start,'source_end':end,'text':value,'reason':error,'phoneme_ids_count':len(ids)})
    for a,b in sentence_spans(text):segment(a,b)
    full=not failures and re.sub(r'\s+','',''.join(s['text'] for s in segments))==re.sub(r'\s+','',text)
    info={'id':ident,'requested_title':row['requested_title'],'original_title':row['original_title'],'source_raw_sha256':hashlib.sha256(Path(row['story_text_path']).read_bytes()).hexdigest(),'source_metadata':row,'normalized_text_sha256':hashlib.sha256((dest/'text.txt').read_bytes()).hexdigest(),'normalization_edits':changes,'voice_id':'en_us_e12nano','compiled_phoneme_profile':'pinned_nano_g2p_numpy_build_v1','segments':segments,'failures':failures,'full_normalized_text_coverage':full,'native_seconds':sum(s['duration_s']+.1 for s in segments),'synthesis_attempts':attempts,'whole_story_PCM_saved':False,'human_listening_age_or_S3_accepted':False}
    (dest/'segments.json').write_text(json.dumps(info,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8')
    result={'id':ident,'segments':len(segments),'failed_clauses':len(failures),'full_text_coverage':full,'native_seconds':info['native_seconds'],'first_failures':failures[:3]};(dest/'RESULT.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8');return result
def main():
    rows=json.loads((ROOT/'harness/en-classics-completion-003/STORY_RESULTS_061.json').read_text())['results'];(BASE/'compiled-stories').mkdir(exist_ok=True)
    pending=[r for r in rows if not (BASE/'compiled-stories'/r['id']).exists()];results=[]
    with concurrent.futures.ProcessPoolExecutor(max_workers=2,initializer=initialize) as pool:
        future={pool.submit(compile_one,r):r['id'] for r in pending}
        for f in concurrent.futures.as_completed(future):
            try:x=f.result()
            except Exception as exc:x={'id':future[f],'worker_failure':repr(exc)}
            results.append(x);print(json.dumps(x,ensure_ascii=False),flush=True);(BASE/'BULK_CHECKPOINT.json').write_text(json.dumps({'done':len(results),'requested':len(pending),'results':results},ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print('Bulk compilation stopped;review failures before packaging',flush=True)
if __name__=='__main__':main()
