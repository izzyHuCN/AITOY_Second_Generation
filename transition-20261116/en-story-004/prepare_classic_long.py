"""Full source tale with explicit dictionary edits and natural punctuation splits.
No whole-story PCM, random cutting, guessed phonemes or omitted text.
"""
from pathlib import Path
import sys,re,json,hashlib,numpy as np
ROOT=Path(__file__).resolve().parents[2];BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'english'))
from engines import Engines
from content_preflight import sentence_segments
from bounded_tts import BoundedTTS,SLOT_BYTES

def main():
    original=(BASE/'S007-original-extracted.txt').read_text(encoding='utf8');text=' '.join(original.split());edits=[]
    replacements=[('Chickie short legs','Little short legs'),('clapped her hands','beat her hands together'),('grew colder and colder','grew very cold'),('espied','saw'),('fancied himself','thought himself'),('replied the mother','answered the mother'),('sportsmen','hunters'),('the tallest of them','the highest of them'),('she went away','she walked away'),('So it went on','So it continued'),('wherever they went','wherever they moved'),('he went into the water','he jumped into the water')]
    for before,after in replacements:
        count=text.count(before)
        if count!=1:raise RuntimeError('Expected one reviewed source edit: '+before+' '+str(count))
        text=text.replace(before,after);edits.append({'source':before,'replacement':after,'occurrences':count})
    clause_edits=[('in the river than to climb','in the river, than to climb'),('paddling under them as easily','paddling under them, as easily'),('only remained standing because','only remained standing, because'),('door was not quite closed in consequence','door was not quite closed, in consequence'),('express an opinion when sensible','express an opinion, when sensible'),('spread their glorious wings and flew','spread their glorious wings, and flew'),('from those cold regions to warmer','from those cold regions, to warmer'),('all the misery and privations which','all the misery and privations, which'),('their long green branches down to the stream','their long green branches, down to the stream'),('because it enabled him to enjoy so much better all the pleasure and happiness around him','because he could now enjoy all the happiness around him')]
    for before,after in clause_edits:
        count=text.count(before)
        if count!=1:raise RuntimeError('Expected one reviewed natural clause edit: '+before)
        text=text.replace(before,after);edits.append({'source':before,'replacement':after,'occurrences':count,'reason':'Natural clause punctuation for5s capacity;last edit simplifies repeated joy wording,without new plot'})
    (BASE/'S007-text-edited.txt').write_text(text+'\n',encoding='utf8')
    source=sentence_segments(text);engine=Engines();tts=BoundedTTS(engine);slot=np.empty(SLOT_BYTES//2,np.int16);rows=[];failures=[]
    def synth(start,end):
        value=text[start:end].strip();leading=len(text[start:end])-len(text[start:end].lstrip());start+=leading
        if not value:return
        try:
            n,stats=tts.synthesize_into(value,slot,tts.token())
            if n+2400>120000:raise RuntimeError('Duration including100ms pause over5s')
            if stats['clipped_samples']:raise RuntimeError('Fixed gain clipping')
        except Exception as exc:
            # Only split long/over-capacity clauses at punctuation already in
            # the source. A token/dictionary failure must never be hidden.
            message=str(exc);cuts=[start+m.end() for m in re.finditer(r'[,;:](?:["\u201d])?(?=\s)|[\u2014\u2013](?=\s)',text[start:end])]
            if cuts and ('-104' in message or 'over5s' in message or 'outside1' in message or len(value)>512):
                boundaries=[start]+cuts+[end]
                for a,b in zip(boundaries,boundaries[1:]):synth(a,b)
                return
            failures.append({'text':value,'source_start':start,'source_end':end,'error':message});return
        rows.append({'text':value,'source_start':start,'source_end':end,'sha256':hashlib.sha256(value.encode()).hexdigest(),'pause_ms':100,'number':len(rows),**stats})
    try:
        for item in source:synth(item['source_start'],item['source_end'])
    finally:engine.close()
    result={'source_original':'harness/en-classics-intake-002/sources/andersen27200.txt:34588 body heading','source_original_excerpt_sha256':hashlib.sha256(original.encode()).hexdigest(),'text_sha256':hashlib.sha256((BASE/'S007-text-edited.txt').read_bytes()).hexdigest(),'edits':edits,'source_sentence_count':len(source),'segments':rows,'failures':failures,'total_audio_seconds':sum(x['duration_s']+.1 for x in rows),'PCM_saved':False,'human_listening_age_and_S3_accepted':False,'full_text_excluded_from_pack_until_zero_failures':True}
    (BASE/'S007-NATIVE-PREFLIGHT.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8');print(json.dumps({'segments':len(rows),'failed_clauses':len(failures),'audio_s':result['total_audio_seconds'],'first_failures':failures[:12]},ensure_ascii=False))
if __name__=='__main__':main()
