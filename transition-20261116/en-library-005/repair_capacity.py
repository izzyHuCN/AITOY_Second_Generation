"""Retain first failures, repair at grammatical/source punctuation boundaries.
Read finished first-pass story files only; never modifies those input files.
"""
from pathlib import Path
import os
for name in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[name]='1'
import sys,re,json,time,ctypes as C,hashlib,concurrent.futures
import numpy as np
BASE=Path(__file__).resolve().parent;sys.path.insert(0,str(BASE))
import compile_library as core
def boundaries(s,a,b):
    v=s[a:b];out=[]
    for m in re.finditer(r'[,;:]|--|[\u2014\u2013]',v):
        p=a+m.end()
        if s[a:p].strip() and s[p:b].strip():out.append((p,'source_punctuation'))
    if out:return out
    clauses=r'(?:(?:as|even) though|as if|so that|although|though|because|unless|until|whereas|when|while|where|which|who|whom|whose)\b'
    verbs=r'(?:saw|see|felt|feel|found|find|ran|run|put|got|get|made|make|kept|keep|began|begin|had|has|have|was|were|is|are|did|does|do|could|would|should|will|can|must|might|went|go|came|come|took|take|stood|stand|heard|hear|looked|[a-z]+ed|[a-z]+ing)\b'
    subject=r'(?:(?:he|she|it|they|we|you|i|there|one|all|some)\b|(?:the|a|an|his|her|their|two|three)\b)'
    patterns=[(r'\s+(?='+clauses+r')','subordinate_clause'),(r'\s+(?=(?:and|but|yet|so|for)\s+(?:'+subject+'|'+verbs+'))','coordinated_clause_or_verb'),(r'\s+(?=that\s+(?:'+subject+'|'+verbs+'))','relative_or_content_clause'),(r'\s+(?=(?:than to|or of|as well as)\b)','comparative_or_parallel_phrase'),(r'\s+(?=(?:with|without|before|after|around|between|towards?|through|under|over|behind|across|among|from|in|on|into|upon|beside)\s+(?:the|a|an|his|her|their|its|this|that|some|these|those)\b)','adverbial_prepositional_phrase')]
    for regex,kind in patterns:
        for m in re.finditer(regex,v,re.I):
            p=a+m.start()
            if len(s[a:p].split())>=4 and len(s[p:b].split())>=3:out.append((p,kind))
    return out
def one(ident):
    original=BASE/'compiled-stories'/ident;dest=BASE/'repaired-stories'/ident;dest.mkdir(parents=True,exist_ok=False);info=json.loads((original/'segments.json').read_text());text=(original/'text.txt').read_text().strip();segments=list(info['segments']);failures=[];attempts=0;slot=np.empty(core.SLOT_SAMPLES,np.int16)
    def synth(a,b,why):
        nonlocal attempts
        while a<b and text[a].isspace():a+=1
        while b>a and text[b-1].isspace():b-=1
        value=text[a:b]
        if not value:return
        attempts+=1;ids=[]
        try:
            _,tokens=core.FRONT(value);missing=[t.text for t in tokens if t.phonemes is None and any(c.isalpha() for c in t.text)]
            if missing:raise ValueError('unresolved_tokens:'+repr(missing))
            ps=''.join(core.en_chunks(tokens));drop=[c for c in ps if c not in core.DEFAULT_VOCABULARY]
            if drop:raise ValueError('unsupported_symbols:'+repr(drop))
            ids=[1]+[core.DEFAULT_VOCABULARY[c] for c in ps]+[2]
            if len(ids)>207 or len(value)>512:raise OverflowError('metadata_capacity')
            arr=(C.c_int32*len(ids))(*ids);flag=C.c_int32(0);stats=(C.c_double*8)();start=time.perf_counter();code=core.DLL.host_tts_ids_into(arr,len(ids),slot.ctypes.data_as(C.POINTER(C.c_int16)),120000,C.byref(flag),stats)
            if code==-104:raise OverflowError('native_PCM_over5s')
            if code:raise ValueError('native_'+str(code))
            n=int(stats[0])
            if n+2400>120000:raise OverflowError('duration_with_pause_over5s')
            if stats[4]:raise ValueError('clipped_'+str(int(stats[4])))
            segments.append({'text':value,'source_start':a,'source_end':b,'sha256':hashlib.sha256(value.encode()).hexdigest(),'pause_ms':100,'phoneme_ids':ids,'phoneme_text_sha256':hashlib.sha256(value.encode()).hexdigest(),'phoneme_profile':'pinned_nano_g2p_numpy_build_v1','samples':n,'duration_s':n/24000,'prepare_ms':(time.perf_counter()-start)*1000,'clipped_samples':int(stats[4]),'PCM_sha256':hashlib.sha256(memoryview(slot).cast('B')[:n*2]).hexdigest(),'native_engine':'same_e12nano_front_decoder_fixed_gain','cut_basis':why});return
        except Exception as exc:
            capacity=isinstance(exc,OverflowError);reason=str(exc)
        if capacity:
            options=boundaries(text,a,b)
            if options:
                p,kind=min(options,key=lambda t:abs((a+b)/2-t[0]));synth(a,p,kind);synth(p,b,kind);return
        failures.append({'source_start':a,'source_end':b,'text':value,'reason':reason,'phoneme_ids_count':len(ids)})
    for failure in info['failures']:synth(failure['source_start'],failure['source_end'],'capacity_repair')
    segments.sort(key=lambda s:s['source_start'])
    for i,s in enumerate(segments):s['number']=i
    coverage=not failures and re.sub(r'\s+','',''.join(s['text'] for s in segments))==re.sub(r'\s+','',text)
    info.update(segments=segments,failures=failures,full_normalized_text_coverage=coverage,native_seconds=sum(s['duration_s']+.1 for s in segments),first_pass_path=str(original/'segments.json'),repair_attempts=attempts,source_text_changed_in_capacity_repair=False)
    (dest/'text.txt').write_text(text+'\n',encoding='utf8');(dest/'segments.json').write_text(json.dumps(info,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8');result={'id':ident,'segments':len(segments),'failed_clauses':len(failures),'full_text_coverage':coverage,'native_seconds':info['native_seconds'],'first_failures':failures[:6]};(dest/'RESULT.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8');return result
def main():
    (BASE/'repaired-stories').mkdir(exist_ok=True);done={};pending={}
    with concurrent.futures.ProcessPoolExecutor(max_workers=1,initializer=core.initialize) as pool:
        while len(done)<61:
            ready=[p.parent.name for p in (BASE/'compiled-stories').glob('*/RESULT.json') if p.parent.name not in done and p.parent.name not in pending]
            for ident in ready:pending[ident]=pool.submit(one,ident)
            for ident,f in list(pending.items()):
                if not f.done():continue
                try:x=f.result()
                except Exception as exc:x={'id':ident,'worker_failure':repr(exc)}
                done[ident]=x;del pending[ident];print(json.dumps(x,ensure_ascii=False),flush=True);(BASE/'REPAIR_CHECKPOINT.json').write_text(json.dumps({'done':len(done),'pending':len(pending),'results':list(done.values())},ensure_ascii=False,indent=2)+'\n',encoding='utf8')
            if len(done)<61:time.sleep(2)
    print('Capacity repair finished;review remaining failures before runtime integration',flush=True)
if __name__=='__main__':main()
