from pathlib import Path
import hashlib, json, shutil, sys, platform, datetime, importlib
ROOT = Path(__file__).resolve().parents[1]
D = ROOT.parents[1]
CORE = ROOT.parents[2]
SPECIAL = ROOT.parents[3]
Q = D / '034_总控验收'
P035 = D / '035' 
P034 = D / '034' / 'Harness-D'

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        while True:
            b = f.read(1024 * 1024)
            if not b: break
            h.update(b)
    return h.hexdigest()

def rec(p):
    return {'path': p.as_posix(), 'bytes': p.stat().st_size, 'sha256': sha(p)}

now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds')
for name in ['locked','data','out','web','tests','scripts']:
    (ROOT / name).mkdir(exist_ok=True)

# --- immutable Q inputs ---
qroot = ROOT / 'locked' / 'source_q'
if qroot.exists(): shutil.rmtree(qroot)
qfiles = []
for src in sorted(Q.rglob('*')):
    if src.is_file():
        rel = src.relative_to(Q)
        if '__pycache__' in rel.parts: continue
        dst = qroot / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        qfiles.append({'rel': rel.as_posix(), **rec(dst)})
# official source and reference labels/evaluation files
copies = {
    'locked/source_official/official_1000.csv': CORE / '新版1000句审阅稿.csv',
    'locked/reference/items214_REF.jsonl': D / '034' / 'Harness-A' / 'items214_REF.jsonl',
    'locked/reference/scores_214_034.csv': D / '034' / 'Harness-A' / 'scores_214_034.csv',
    'locked/reference/whisper_blind_800.jsonl': D / '033' / 'Harness-A' / 'whisper_blind_800.jsonl',
}
for rel, src in copies.items():
    dst = ROOT / rel; dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
# previous 034 baseline source copies (do not modify originals)
base_names = ['scripts/server_034.py','scripts/ui_smoke_034.mjs','scripts/rule_probe_034.mjs','scripts/server_smoke_034.py','scripts/handoff_034.py','scripts/verify_034.py','tests/core.test.mjs','START_034.cmd']
base_files = {}
for rel in base_names:
    src = P034 / rel
    if not src.exists(): continue
    dst = ROOT / 'locked' / 'base_034' / rel
    dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, dst)
    base_files[rel] = rec(src)
web_names = ['index.html','style.css','app.js','core.js','data.js']
web_copies = []
for name in web_names:
    src = P034 / 'web' / name
    if src.exists(): web_copies.append({'name': name, **rec(src)})
# if web not already present, copy the five top-level source files; audio/assets were copied earlier in workspace
for name in web_names:
    dst = ROOT / 'web' / name
    if not dst.exists() and (P034 / 'web' / name).exists(): shutil.copy2(P034 / 'web' / name, dst)

# --- model/runtime inventory ---
ALIGN = SPECIAL / 'voice-diversity' / 'align-local'
model_files = [rec(p) for p in sorted((ALIGN / 'model').glob('*')) if p.is_file()]
runtime = {
    'python': sys.version.split()[0], 'platform': platform.platform(),
    'machine': platform.machine(),
}
sys.path.insert(0, str(ALIGN / 'deps'))
for mod in ['faster_whisper','ctranslate2','numpy']:
    try:
        m = importlib.import_module(mod)
        runtime[mod + '_version'] = getattr(m, '__version__', 'unknown')
    except Exception as e:
        runtime[mod + '_version_error'] = repr(e)

inputs = {
    'schema':'aitoy.035.harness_d.input_versions.v1',
    'captured_local': now,
    'role':'Read-only inputs for 035 Harness-D; copies live only below locked or web in this role directory.',
    'source_q': qfiles,
    'reference_copies': [{'rel': rel, **rec(ROOT / rel), 'original': rec(src)} for rel, src in copies.items()],
    'official_csv': rec(ROOT / 'locked/source_official/official_1000.csv'),
    'items214_ref': rec(ROOT / 'locked/reference/items214_REF.jsonl'),
    'scores_214_034': rec(ROOT / 'locked/reference/scores_214_034.csv'),
    'whisper_blind_800': rec(ROOT / 'locked/reference/whisper_blind_800.jsonl'),
    'prev034_baseline_web': web_copies,
    'prev034_reference_scripts': base_files,
    'whisper_runtime': runtime,
    'whisper_model_files': model_files,
    'whisper_model_dir': (ALIGN / 'model').as_posix(),
    'keyword_rules': rec(ROOT / 'locked/KEYWORD_RULES_035.json'),
}
(ROOT / 'locked' / 'INPUT_VERSIONS.json').write_text(json.dumps(inputs, ensure_ascii=False, indent=2), encoding='utf-8')

design = {
 'schema':'aitoy.035.harness_d.design_lock.v1',
 'locked_local': now,
 'status':'frozen_before_any_035_acoustic_or_eval_replay',
 'scope':'Offline PC replay research only: 800 target whisper rows + 214 auxiliary whisper rows (user_orig23, user_para41, public100, oos50); no sealed material / S05.',
 'non_negotiable_boundary':'Never direct-answer; explicit yes required after confirm_pending; official cached answer text only after yes; no auto mic or auto playback; no cloud upload; no raw audio saved. This batch does not run new ASR inference and does not claim board acceptance.',
 'historical_inputs':'Q/gate.py, phonetic_whisper.csv and whisper transcript files are prior 034 evidence. 035 only recomputes deterministic text views from the provided transcripts; it does not rerun Whisper.',
 'matcher_modes':{
   'char_baseline':{'threshold_cost':0.17,'require_unique_top':True,'score':'Levenshtein/max_len over lowercase ASCII letters only, Q/textprobe independent BigInt port; ties compared as exact rational d/max_len.','source':'Q char columns / official library'},
   'phonetic_enhanced':{'threshold_cost':0.17,'require_unique_top':True,'rule':'Q/gate.py shadow semantics: ok(m) iff ties==1 and cost<=0.17 and normalized transcript nonempty. Choose char when char valid else sound when sound valid. If both valid but different official answer tuples, abstain. Never direct answer.','source':'precomputed phonetic_whisper.csv only, joined by normalized text; no hidden truth/hit fields used for routing'}
 },
 'proposal_guards':{
   'order':['empty_input','tie_ambiguous','low_similarity','negation_mismatch','polarity_mismatch','question_type_mismatch','theme_conflict','confirm_candidate'],
   'negation_mismatch':'Transcript and candidate question must both have the same presence/absence of a negation cue (not strict equality of which cue word; this tolerates dont vs wont while preserving reversal detection).',
   'polarity_mismatch':'Only explicit positive/negative vocabulary in bundle.emotion_polarity; conflict only when transcript and candidate have opposite nonzero polarity. Neutral is not a conflict.',
   'question_type_mismatch':'First-token shallow type: when/where/what/which/who/whom/whose/why/how; auxiliary-leading yes/no; otherwise statement. Unknown types if any use first five letters.',
   'theme_conflict':'Reuse frozen 034 theme_cues; do not add new theme words in 035.',
   'meaning':'Lexical guards are conservative heuristics, not semantic truth or probability. Any hit => clarify/retry; never answer.'
 },
 'keyword_recall':{
   'rules_file':'locked/KEYWORD_RULES_035.json','count':40,'scope':'the 40 distinct intents represented by the 41 user_para paraphrases only',
   'policy':'Match lowercased normalized spaces transcript. Take matches with maximum priority; unique top intent wins; equal top priority multiple distinct intents => ambiguous. Among official questions with that intent choose the char-nearest that passes all proposal guards. If none, blocked. It is an independent advisory/diagnostic candidate, never auto-commits and still needs explicit yes. Also evaluated standalone across all 1014 rows.'
 },
 'state_machine':{'phases':['idle','confirm_pending','clarify','rejected','answer_ready','playing','completed'],'yes_required':True,'manual_selection':'top3 only or a displayed recall candidate; always returns to confirm_pending and clears answer','answer_source':'61 official answer groups only, from bundle answers; no free text/generated answer','play':'explicit click, WAV SHA-256 verified before play_requested; failures remain answer_ready with typed error','no_answer_on_clarify':True},
 'interface_time_claims':{'first_confirm_syllable':'unmeasured','final_answer_onset':'unmeasured','timings_displayed':'ASR ms from live local Whisper only when requested; precomputed ASR elapsed is historical background, retrieval ms is measured in browser. No new latency acceptance is claimed.'},
 'ui_requirement':'Keep 034 loopback service/page (18734) untouched. 035 independent directory and random loopback port. Toggle char/phonetic. Show raw transcript, matched topic, original/phonetic candidate and change reason, top3, confidence proxy (1-cost not probability), confirmation, final cached answer and timings. One-click start/stop.'
}
(ROOT / 'locked' / 'DESIGN_035.json').write_text(json.dumps(design, ensure_ascii=False, indent=2), encoding='utf-8')

# final manifest over all immutable copies except itself
m_files = sorted([p for p in (ROOT / 'locked').rglob('*') if p.is_file() and p.name != 'LOCK_MANIFEST.sha256'])
m_lines = [sha(p) + '  ' + p.relative_to(ROOT).as_posix() for p in m_files]
(ROOT / 'locked' / 'LOCK_MANIFEST.sha256').write_text('\n'.join(m_lines) + '\n', encoding='utf-8')
summary = {'schema':'aitoy.035.harness_d.lock_summary.v1','captured_local':now,'lock_manifest_sha256':sha(ROOT / 'locked' / 'LOCK_MANIFEST.sha256'),'locked_file_count':len(m_lines),'source_q_file_count':len(qfiles),'runtime':runtime}
(ROOT / 'out' / 'LOCK_SUMMARY_035.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(summary, ensure_ascii=False))
