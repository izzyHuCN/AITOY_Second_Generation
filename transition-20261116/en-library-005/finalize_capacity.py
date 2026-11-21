"""Third native pass, syntax-safe boundaries and bounded punctuation pauses."""
from pathlib import Path
import os
for key in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[key]='1'
import sys,json,re,ctypes as C,time,hashlib,concurrent.futures
import numpy as np
BASE=Path(__file__).resolve().parent;sys.path.insert(0,str(BASE));import compile_library as core
def one(ident):
    src=BASE/'repaired-stories'/ident;out=BASE/'final-stories'/ident;out.mkdir(parents=True,exist_ok=False);info=json.loads((src/'segments.json').read_text());syntax=json.loads((BASE/'syntax-boundaries'/(ident+'.json')).read_text());by={(x['source_start'],x['source_end']):x for x in syntax['segments']};text=(src/'text.txt').read_text().strip();rows=list(info['segments']);failed=[];omissions=[];slot=np.empty(core.SLOT_SAMPLES,np.int16)
    def synth(a,b,options,why):
        while a<b and text[a].isspace():a+=1
        while b>a and text[b-1].isspace():b-=1
        value=text[a:b]
        if not value:return
        if not re.search(r'[A-Za-z0-9]',value):
            omissions.append({'start':a,'end':b,'text':value,'reason':'nonspoken_layout_rule_no_letters_or_digits'});return
        ids=[]
        try:
            _,tokens=core.FRONT(value);missing=[t.text for t in tokens if t.phonemes is None and any(c.isalpha() for c in t.text)]
            if missing:raise ValueError('unresolved_text_tokens:'+repr(missing))
            ps=''.join(core.en_chunks(tokens));dropped=[c for c in ps if c not in core.DEFAULT_VOCABULARY]
            if dropped:raise ValueError('unsupported_phoneme_symbols:'+repr(dropped))
            ids=[1]+[core.DEFAULT_VOCABULARY[c] for c in ps]+[2]
            if len(ids)>207 or len(value)>512:raise OverflowError('metadata_capacity')
            if len(ids)<3:raise ValueError('spoken_text_has_no_phonemes')
            arr=(C.c_int32*len(ids))(*ids);flag=C.c_int32(0);stats=(C.c_double*8)();start=time.perf_counter();rc=core.DLL.host_tts_ids_into(arr,len(ids),slot.ctypes.data_as(C.POINTER(C.c_int16)),120000,C.byref(flag),stats)
            if rc==-104:raise OverflowError('PCM_over5s')
            if rc:raise ValueError('native_'+str(rc))
            n=int(stats[0]);available=max(0,(120000-n)//24);pause=min(100,available)
            # The sentence/phrase output is never trimmed. Only extra silence
            # may be shorter near the fixed capacity, and its exact value is saved.
            if stats[4]:raise ValueError('clipping_'+str(int(stats[4])))
            rows.append({'text':value,'source_start':a,'source_end':b,'sha256':hashlib.sha256(value.encode()).hexdigest(),'pause_ms':pause,'phoneme_ids':ids,'phoneme_text_sha256':hashlib.sha256(value.encode()).hexdigest(),'phoneme_profile':'pinned_nano_g2p_numpy_build_v1','samples':n,'duration_s':n/24000,'prepare_ms':(time.perf_counter()-start)*1000,'clipped_samples':int(stats[4]),'PCM_sha256':hashlib.sha256(memoryview(slot).cast('B')[:n*2]).hexdigest(),'native_engine':'same_e12nano_front_decoder_fixed_gain','cut_basis':why});return
        except Exception as exc:capacity=isinstance(exc,OverflowError);reason=str(exc)
        if capacity:
            possible=[x for x in options if a<x[0]<b and text[a:x[0]].strip() and text[x[0]:b].strip()]
            if possible:
                pos,kind=min(possible,key=lambda x:abs((a+b)/2-x[0]));synth(a,pos,options,kind);synth(pos,b,options,kind);return
        failed.append({'source_start':a,'source_end':b,'text':value,'reason':reason,'phoneme_ids_count':len(ids)})
    for f in info['failures']:
        s=by[(f['source_start'],f['source_end'])];assert s['text_sha256']==hashlib.sha256(f['text'].encode()).hexdigest();options=[(f['source_start']+x['offset'],x['kind']) for x in s['boundaries']];synth(f['source_start'],f['source_end'],options,'syntax_capacity_repair')
    rows.sort(key=lambda s:s['source_start'])
    for i,s in enumerate(rows):s['number']=i
    reading=text
    for x in sorted(omissions,key=lambda q:q['start'],reverse=True):reading=reading[:x['start']]+reading[x['end']:]
    coverage=not failed and re.sub(r'\s+','',''.join(s['text'] for s in rows))==re.sub(r'\s+','',reading)
    info.update(segments=rows,failures=failed,full_normalized_text_coverage=coverage,layout_only_omissions=omissions,all_narrative_words_and_digits_preserved=coverage,native_seconds=sum(s['duration_s']+s['pause_ms']/1000 for s in rows),capacity_silence_policy='up to100ms added silence,shortened only to stay within5s;nativePCM never clipped',final_content_compiler='pinned upstream fullG2P + spaCy syntax boundaries at build time;native nano at runtime')
    (out/'text.txt').write_text(text+'\n',encoding='utf8');(out/'segments.json').write_text(json.dumps(info,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8');result={'id':ident,'segments':len(rows),'failed_clauses':len(failed),'full_text_coverage':coverage,'native_seconds':info['native_seconds'],'layout_only_omissions':len(omissions),'first_failures':failed[:8]};(out/'RESULT.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8');return result
def main():
    (BASE/'final-stories').mkdir(exist_ok=True);done={};pending={};start=time.monotonic()
    with concurrent.futures.ProcessPoolExecutor(max_workers=1,initializer=core.initialize) as pool:
        while len(done)<61:
            for p in (BASE/'syntax-boundaries').glob('S*.json'):
                ident=p.stem
                if ident not in done and ident not in pending:pending[ident]=pool.submit(one,ident)
            for ident,f in list(pending.items()):
                if not f.done():continue
                try:x=f.result()
                except Exception as exc:x={'id':ident,'worker_failure':repr(exc)}
                done[ident]=x;del pending[ident];print(json.dumps(x,ensure_ascii=False),flush=True);(BASE/'FINAL_CHECKPOINT.json').write_text(json.dumps({'done':len(done),'pending':len(pending),'results':list(done.values())},ensure_ascii=False,indent=2)+'\n',encoding='utf8')
            if len(done)<61:
                if time.monotonic()-start>7200:raise RuntimeError('Syntax preparation timeout')
                time.sleep(2)
if __name__=='__main__':main()
