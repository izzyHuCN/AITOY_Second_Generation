from pathlib import Path
import json,re,ctypes as C,collections,hashlib,time
ROOT=Path(__file__).resolve().parents[2];BASE=Path(__file__).resolve().parent
class Stats(C.Structure):_fields_=[(s,C.c_uint16) for s in ['tokens','lexicon_words','oov_words','chunks','ids','dropped','arena_peak']]
def main():
    rows=json.loads((ROOT/'harness/en-classics-completion-003/STORY_RESULTS_061.json').read_text())['results'];vocab=collections.Counter();texts={}
    for row in rows:
        text=Path(row['story_text_path']).read_text(encoding='utf-8-sig');texts[row['id']]=text;vocab.update(re.findall(r"[a-z]+(?:'[a-z]+)?",text.lower()))
    allresults={}
    for label,path in [('gold',ROOT/'english/build/babytalk_host.dll'),('gold_silver',BASE/'native/babytalk_host_silver.dll')]:
        dll=C.CDLL(str(path));dll.host_g2p.argtypes=[C.c_char_p,C.POINTER(C.c_int32),C.c_int];dll.host_g2p_stats.argtypes=[C.POINTER(Stats)];bad={};start=time.perf_counter()
        for word,count in sorted(vocab.items()):
            ids=(C.c_int32*207)();s=Stats();code=dll.host_g2p(word.encode(),ids,207);dll.host_g2p_stats(C.byref(s))
            if code<=0 or s.oov_words or s.dropped:bad[word]={'occurrences':count,'code':code,'oov':s.oov_words,'dropped':s.dropped}
        allresults[label]={'dll_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'unique_tokens':len(vocab),'bad_token_types':len(bad),'bad_token_occurrences':sum(x['occurrences'] for x in bad.values()),'elapsed_s':time.perf_counter()-start,'bad_words':bad}
    remaining=allresults['gold_silver']['bad_words'];per=[]
    for row in rows:
        text=texts[row['id']];words=re.findall(r"[a-z]+(?:'[a-z]+)?",text.lower());bad=sorted(set(words)&set(remaining));per.append({'id':row['id'],'title':row['requested_title'],'words':len(words),'unresolved_types':len(bad),'unresolved':bad})
    (BASE/'PRONUNCIATION_AUDIT.json').write_text(json.dumps({'comparisons':allresults,'stories':per},ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps({'comparison':{k:{n:v for n,v in a.items() if n!='bad_words'} for k,a in allresults.items()},'remaining_words':remaining,'by_story':per},ensure_ascii=False))
if __name__=='__main__':main()
