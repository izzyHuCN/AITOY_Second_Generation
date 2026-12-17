from pathlib import Path
import csv, json, hashlib, re, datetime, sys
ROOT = Path(__file__).resolve().parents[1]
D = ROOT.parents[1]; CORE = ROOT.parents[2]

def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()

def norm(t): return re.sub('[^a-z]','',t.lower())
b = json.loads((D/'034'/'Harness-D'/'data'/'review_bundle_034.json').read_text(encoding='utf-8'))
questions = b['questions']; answers = b['answers']; qids={q['qid']:q for q in questions}; aids={a['answer_id']:a for a in answers}
# lock files unchanged and present
for a in answers:
    p=ROOT/'web'/a['wav_rel']
    assert p.exists() and sha(p)==a['wav_sha256'], a['answer_id']
for s in b['samples']:
    p=ROOT/'web'/s['wav_rel']; assert p.exists() and sha(p)==s['wav_sha256'], s['sample_id']

# phonetic precomputed records are transcript->timestamps/costs, NO truth/hit/pcm/group stored at runtime
ph=list(csv.DictReader((ROOT/'locked/source_q/phonetic_whisper.csv').open(encoding='utf-8-sig',newline='')))
by={}
collisions=[]
for r in ph:
    nt=norm(r['text'])
    x={'normalized':nt,'text':r['text'],
       'char':{'qid':r['char'],'cost':float(r['char_cost']),'ties':int(r['char_ties'])},
       'sound':{'qid':r['sound'],'cost':float(r['sound_cost']),'ties':int(r['sound_ties'])}}
    for k in ['char','sound']:
        if x[k]['qid'] and x[k]['qid'] not in qids: raise AssertionError((k,x[k]['qid']))
    if nt in by and (by[nt]['char']!=x['char'] or by[nt]['sound']!=x['sound']): collisions.append((nt,by[nt],x))
    else: by[nt]=x
if collisions:
    print('COLLISIONS',len(collisions),collisions[:5]); sys.exit(1)
records=sorted(by.values(),key=lambda x:x['normalized'])
# Raw gate count independent of truth
from collections import Counter
raw=Counter()
for r in ph:
    if not r['text'].strip():
        raw['empty']+=1; continue
    c=r['char_ties']=='1' and float(r['char_cost'])<=0.17
    s=r['sound_ties']=='1' and float(r['sound_cost'])<=0.17
    if c and s:
        # official runtime answer-id comparison equals truth compare for these answer groups (each intent maps one answer text)
        diff=qids[r['char']]['answer_id'] != qids[r['sound']]['answer_id']
        if diff: raw['both_valid_conflict']+=1
        else: raw['char_preferred_same_answer']+=1
    elif c: raw['char_only']+=1
    elif s: raw['sound_only']+=1
    else: raw['abstain']+=1
raw['total']=len(ph)

pos=['happy','happier','glad','excited','proud','cheerful','joyful','smile','smiling','love','loved','loves','fun','enjoy','enjoying','favorite','wonderful','awesome','laugh','laughing','good','great','better','best']
neg=['sad','unhappy','angry','mad','furious','annoyed','frustrated','upset','worried','worry','worries','worrying','scared','scary','afraid','frightened','frightening','terrified','lonely','alone','hurt','hurts','hurted','bullied','bully','bullying','cry','crying','cried','nightmare','nightmares','hate','horrible','terrible','awful','anxious','nervous','jealous','embarrassed','ashamed','sorry','bad']
assert not (set(pos)&set(neg))

out=dict(b)
out.update({
 'schema':'aitoy.035.harness_d.review_bundle.v1', 'created_local':datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds'),
 'title':'035 Harness-D PC离线研究回放：原字符 / 近音增强（034 页面基座，冻结旁路）',
 'status':'research_pc_shadow_fixture_pending_review', 'signable':False, 'acceptance_claimed':False,
 'simulated_ui_fixture':True,'human_data':False,
 'disclosure':'本页面是电脑离线强模型/文本匹配研究演示，不是S3板端、不是验收、不是正式版本、不代表用户批准。原声学top1仅并排展示，不参与字符/近音/召回路由。全部状态与点击均标为研究夹具；不打开麦克风除非显式点击，不自动播放，不上传。',
 'provenance':{
   'lock_manifest_sha256':sha(ROOT/'locked/LOCK_MANIFEST.sha256'),
   'official_csv_sha256':sha(ROOT/'locked/source_official/official_1000.csv'),
   'phonetic_whisper_sha256':sha(ROOT/'locked/source_q/phonetic_whisper.csv'),
   'gate_py_sha256':sha(ROOT/'locked/source_q/gate.py'),
   'paired_csv_sha256':sha(ROOT/'locked/source_q/paired.csv'),
   'replay20_csv_sha256':sha(ROOT/'locked/source_q/replay20.csv'),
   'keyword_rules_sha256':sha(ROOT/'locked/KEYWORD_RULES_035.json'),
   'design_sha256':sha(ROOT/'locked/DESIGN_035.json'),
   'textprobe_py_source_sha256':sha(ROOT/'locked/source_prev033/textprobe.py'),
   'lock_amendment_sha256':sha(ROOT/'locked/AMENDMENT_001_SOURCE_LOCK.json'),
   'base_034_bundle_sha256':sha(D/'034'/'Harness-D'/'data'/'review_bundle_034.json'),
   'impl_note':'Runtime bundle omits pcm/group/truth/hit. Phonetic records are joined only by normalized current transcript to precomputed char/sound candidate metadata. Truth used only in separate offline evaluator.'
 },
 'thresholds':{'max_normalized_edit_cost':0.17,'max_mic_record_ms':10000,'max_local_wav_bytes':2000000,'legacy_034_display_threshold':0.25},
 'guard_order':['empty_input','tie_ambiguous','low_similarity','negation_mismatch','polarity_mismatch','question_type_mismatch','theme_conflict','confirm_candidate'],
 'emotion_polarity':{'positive':pos,'negative':neg,'policy':'Only opposite nonzero polarity conflicts; neutral with any is not a conflict. Lexical heuristic, not sentiment truth.'},
 'phonetic_records':records,
 'phonetic_gate_policy':{'threshold_cost':0.17,'require_ties':1,'char_wins_if_both_valid_same_answer':True,'both_valid_different_official_answer':'tie_ambiguous','raw_counts_computed_in_build':dict(raw),'note':'Shadow replay only from precomputed whisper phonetic CSV; no new ASR/model run in 035. Truth not included in runtime records.'},
 'keyword_policy':{'advisory_only':'Recall candidate is a visible independent proposal requiring its own explicit yes; it is never auto-confirmed and never answers.','rules':'keyword_rules are embedded for deterministic runtime; see locked/KEYWORD_RULES_035.json','max_priority_wins':True,'same_top_priority_multiple_intents':'ambiguous'},
 'keyword_rules':json.loads((ROOT/'locked/KEYWORD_RULES_035.json').read_text(encoding='utf-8'))['rules'],
 'matching':{'char':'independent BigInt Myers Levenshtein port of Q/textprobe.py; lowercase ASCII letters; cost=d/maxlen; threshold0.17; exact rational tie compare',
             'phonetic':'join normalized transcript to precomputed phonetic_whisper row; Q/gate.py shadow; char if valid else sound; both valid diff official answer => abstain; then same defense guards',
             'keyword':'deterministic hand-authored rules for 40 paraphrase intents only; choose guard-compatible char-nearest official question within winning intent',
             'confidence':'similarity=1-cost is a display proxy only, not calibrated probability'},
 'runtime_notes':['never direct answer; confirm_yes is explicit action; answer only from 61 official cached texts','audio is played only by separate explicit click after SHA-256 integrity check; default nothing auto-starts','No raw microphone audio is saved; live local Whisper optional and offline','ASR elapsed for precomputed transcript is historical; only explicit local Whisper request reports a new ASR timing'],
})
out['local_server']={'service':'aitoy.035.harness_d.local_server.v1','bind':'127.0.0.1 random port, never 18734 (034 reserved)','start':'START_035.cmd','stop':'STOP_035.cmd','whisper_model_dir':'voice-diversity/align-local/model','offline':True}
# preserve only declared keys plus updated
(ROOT/'data').mkdir(exist_ok=True)
(ROOT/'data/review_bundle_035.json').write_text(json.dumps(out,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
# JS bundle: JSON inside assignment; same serialization with ensure ascii false
(ROOT/'web/data.js').write_text('window.AITOY035_DATA = '+json.dumps(out,ensure_ascii=False,separators=(',',':'))+';'+chr(10),encoding='utf-8')
summary={'schema':'aitoy.035.harness_d.build.v1','status':'pass','questions':len(questions),'answers':len(answers),'samples':len(b['samples']),'phonetic_rows':len(ph),'phonetic_records':len(records),'collisions':len(collisions),'raw_gate_counts':dict(raw),'polarity_positive':len(pos),'polarity_negative':len(neg),'keyword_rules':len(out['keyword_rules']),'bundle_sha256':sha(ROOT/'data/review_bundle_035.json'),'data_js_sha256':sha(ROOT/'web/data.js'),'lock_manifest_sha256':sha(ROOT/'locked/LOCK_MANIFEST.sha256')}
(ROOT/'out/BUILD_035.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False))
