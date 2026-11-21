"""Content-build-only dependency boundaries. No runtime/S3 parser dependency."""
from pathlib import Path
import json,re,hashlib,time,os
for key in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS']:os.environ[key]='1'
import spacy
BASE=Path(__file__).resolve().parent
def main():
    model=spacy.load('en_core_web_sm',exclude=['lemmatizer']);out=BASE/'syntax-boundaries';out.mkdir(exist_ok=True);done=set();start=time.monotonic()
    while len(done)<61:
        for p in (BASE/'repaired-stories').glob('*/RESULT.json'):
            ident=p.parent.name
            if ident in done:continue
            d=json.loads(p.with_name('segments.json').read_text());records=[]
            for failure in d['failures']:
                value=failure['text'];doc=model(value);protected=[(s.start_char,s.end_char,'noun_chunk') for s in doc.noun_chunks]+[(s.start_char,s.end_char,'named_entity') for s in doc.ents]
                for m in re.finditer(r'\b(?:as soon as|as well as|in order to|in spite of|not only|at least|such as|instead of|as if|as though|even though)\b',value,re.I):protected.append((m.start(),m.end(),'fixed_expression'))
                # A compound name or a phrasal verb is not split internally.
                for t in doc:
                    if t.dep_=='prt':protected.append((min(t.idx,t.head.idx),max(t.idx+len(t.text),t.head.idx+len(t.head.text)),'phrasal_verb'))
                candidates={}
                for t in doc:
                    if t.i==0 or t.is_punct:continue
                    positions=[]
                    if t.dep_ in {'advcl','ccomp','xcomp','acl','relcl','appos','prep','parataxis','conj','dobj','pobj','attr','nsubj','nsubjpass'}:
                        members=list(t.subtree);first=min(m.idx for m in members);positions.append((first,'dependency_'+t.dep_))
                    if t.dep_=='ROOT' and t.pos_ in {'VERB','AUX'}:positions.append((t.idx,'subject_predicate'))
                    for index,kind in positions:
                        if not value[:index].strip() or not value[index:].strip():continue
                        if len(value[:index].split())<2 or len(value[index:].split())<2:continue
                        if any(a<index<b for a,b,_ in protected):continue
                        before=value[:index].rstrip()
                        # Keep a preposition/particle with its complement.
                        if re.search(r'\b(?:of|to|with|at|in|on|for|from|by|into|over|under)$',before,re.I):continue
                        candidates[index]=kind
                records.append({'source_start':failure['source_start'],'source_end':failure['source_end'],'text_sha256':hashlib.sha256(value.encode()).hexdigest(),'protected_spans':protected,'boundaries':[{'offset':k,'kind':v} for k,v in sorted(candidates.items())],'tokens':[(t.text,t.dep_,t.pos_,t.head.text) for t in doc]})
            (out/(ident+'.json')).write_text(json.dumps({'id':ident,'model':'en_core_web_sm-3.8.0','spacy':spacy.__version__,'content_build_only':True,'segments':records},ensure_ascii=False,indent=2)+'\n',encoding='utf8');done.add(ident);print(ident,len(records),'syntax suggestions',flush=True)
        if len(done)<61:
            if time.monotonic()-start>7200:raise RuntimeError('First-stage completion timeout')
            time.sleep(2)
if __name__=='__main__':main()
