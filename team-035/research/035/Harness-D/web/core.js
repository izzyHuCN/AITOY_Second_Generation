(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.AITOY035_CORE = factory();
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';
  const CORE_VERSION = 'aitoy.035.harness_d.core.v1';
  const STATE_SCHEMA = 'aitoy.035.harness_d.state.v1';
  const EVENT_SCHEMA = 'aitoy.035.harness_d.event.v1';
  const MATCHER_MODES = ['char', 'phonetic'];
  const GUARD_ORDER = ['empty_input', 'tie_ambiguous', 'low_similarity', 'negation_mismatch', 'polarity_mismatch', 'question_type_mismatch', 'theme_conflict', 'confirm_candidate'];
  const TRANSCRIPT_SOURCES = ['precomputed_blind_transcript_033', 'synthetic_text_test', 'local_whisper_replay', 'live_microphone'];
  const THRESHOLD_COST = 0.17;
  class TransitionError extends Error {
    constructor(code, message) { super(message || code); this.name = 'TransitionError'; this.code = code; }
  }
  function clone(x) { return JSON.parse(JSON.stringify(x)); }
  function normalizeMatchText(text) { return (text == null ? '' : String(text)).toLowerCase().replace(/[^a-z]/g, ''); }
  function myersDistance(x, y) {
    if (!x.length) return y.length;
    const eq = new Map();
    for (let i = 0; i < x.length; i++) { const ch = x[i]; eq.set(ch, (eq.get(ch) || 0n) | (1n << BigInt(i))); }
    const hi = 1n << BigInt(x.length - 1);
    let n = x.length, p = -1n, m = 0n;
    for (const ch of y) {
      const u = (eq.get(ch) || 0n) | m;
      const t = (((u & p) + p) ^ p) | u;
      let a = m | ~(t | p), b = p & t;
      n += Number(Boolean(a & hi)) - Number(Boolean(b & hi));
      a = 1n | (a << 1n);
      p = (b << 1n) | ~(a | t);
      m = a & t;
    }
    return n;
  }
  function tokenize(text) {
    const t = (text == null ? '' : String(text)).toLowerCase().replace(/[\u2018\u2019]/g, "'");
    return t.match(/[a-z]+(?:'[a-z]+)?/g) || [];
  }
  function canonicalToken(tok) {
    if (tok.length > 3 && tok.endsWith("n't")) return tok.slice(0, -3) + 'nt';
    return tok.replace(/'/g, '');
  }
  function negationCues(text, bundle) {
    const set = new Set((bundle.negation_cues || []).map(String));
    const out = new Set();
    for (const tok of tokenize(text)) { const c = canonicalToken(tok); if (set.has(c)) out.add(c); }
    return Array.from(out).sort();
  }
  function themeConflict(text, topic, bundle) {
    const tokens = new Set(tokenize(text).map(t => t.replace(/'/g, '')));
    const hits = [];
    for (const [otherTopic, cues] of Object.entries(bundle.theme_cues || {})) {
      if (otherTopic === topic) continue;
      for (const cue of cues) if (tokens.has(cue)) hits.push(cue);
    }
    return Array.from(new Set(hits)).sort();
  }
  function emotionPolarity(text, bundle) {
    const p = new Set((bundle.emotion_polarity && bundle.emotion_polarity.positive) || []);
    const n = new Set((bundle.emotion_polarity && bundle.emotion_polarity.negative) || []);
    const toks = new Set(tokenize(text).map(t => t.replace(/'/g, '')));
    const pos = Array.from(toks).filter(t => p.has(t)).sort();
    const neg = Array.from(toks).filter(t => n.has(t)).sort();
    let label = 'neutral';
    if (pos.length && !neg.length) label = 'positive';
    else if (neg.length && !pos.length) label = 'negative';
    else if (pos.length && neg.length) label = 'mixed';
    return { label, positive_cues: pos, negative_cues: neg };
  }
  function questionType(text) {
    const t = tokenize(text);
    if (!t.length) return 'unknown';
    const first = t[0];
    if (['when','where','what','which','who','whom','whose','why','how'].includes(first)) return 'wh_' + first;
    if (['do','does','did','can','could','will','would','should','is','are','am','was','were','have','has','had','may','might','shall'].includes(first)) return 'yes_no';
    return 'statement';
  }
  function getQuestion(bundle, qid) { return (bundle.questions || []).find(q => q.qid === qid) || null; }
  function getAnswerForQid(bundle, qid) { const q = getQuestion(bundle, qid); return q ? (bundle.answers || []).find(a => a.answer_id === q.answer_id) || null : null; }
  function rankCandidates(text, bundle) {
    const normalized = normalizeMatchText(text);
    if (!normalized.length) return { normalized, query_len: 0, candidates: [], tie: false, tie_count: 0, best_distance: null, best_max_len: null, best_cost: null, best_similarity: null, gap_to_next_distinct: null };
    const all = (bundle.questions || []).map(q => { const d = myersDistance(q.match_text, normalized); const m = Math.max(q.match_len, normalized.length); return { q, d, m }; });
    all.sort((a, b) => { const v = a.d * b.m - b.d * a.m; if (v !== 0) return v; return a.q.qid < b.q.qid ? -1 : (a.q.qid > b.q.qid ? 1 : 0); });
    if (!all.length) throw new TransitionError('empty_library', 'Question library is empty');
    const best = all[0];
    const tieCount = all.filter(r => r.d * best.m === best.d * r.m).length;
    const candidates = all.slice(0, 3).map(r => ({ qid: r.q.qid, text: r.q.text, topic: r.q.topic, intent: r.q.intent, distance: r.d, max_len: r.m, cost: r.d / r.m, similarity: 1 - r.d / r.m }));
    let next = null;
    for (let i = 1; i < all.length; i++) { if (all[i].d * best.m !== best.d * all[i].m) { next = all[i].d / all[i].m; break; } }
    return { normalized, query_len: normalized.length, candidates, tie: tieCount > 1, tie_count: tieCount, best_distance: best.d, best_max_len: best.m, best_cost: best.d / best.m, best_similarity: 1 - best.d / best.m, gap_to_next_distinct: next == null ? null : next - best.d / best.m };
  }
  function candidateDefense(text, q, bundle) {
    const tc = negationCues(text, bundle), cc = negationCues(q.text, bundle);
    const negMatch = (tc.length > 0) === (cc.length > 0);
    const tp = emotionPolarity(text, bundle), cp = emotionPolarity(q.text, bundle);
    const polConflict = tp.label !== 'neutral' && cp.label !== 'neutral' && tp.label !== 'mixed' && cp.label !== 'mixed' && tp.label !== cp.label;
    const tt = questionType(text), ct = questionType(q.text);
    const qtConflict = tt !== 'statement' && ct !== 'statement' && tt !== 'unknown' && ct !== 'unknown' && tt !== ct;
    const th = themeConflict(text, q.topic, bundle);
    const hits = [];
    if (!negMatch) hits.push('negation_mismatch');
    if (polConflict) hits.push('polarity_mismatch');
    if (qtConflict) hits.push('question_type_mismatch');
    if (th.length) hits.push('theme_conflict');
    return { hits, negation: { transcript_cues: tc, candidate_cues: cc, match: negMatch }, polarity: { transcript: tp, candidate: cp, match: !polConflict }, question_type: { transcript: tt, candidate: ct, match: !qtConflict }, theme_conflict_cues: th };
  }
  const recMaps = new WeakMap(), regMaps = new WeakMap();
  function recordMap(bundle) {
    let m = recMaps.get(bundle); if (m) return m;
    m = new Map(); for (const r of (bundle.phonetic_records || [])) m.set(r.normalized, r); recMaps.set(bundle, m); return m;
  }
  function findPhoneticRecord(text, bundle) { return recordMap(bundle).get(normalizeMatchText(text)) || null; }
  function rawChannel(rec, key) {
    if (!rec) return null; const c = rec[key]; const valid = !!(c && c.qid && c.ties === 1 && c.cost <= THRESHOLD_COST); return { qid: c ? c.qid : '', cost: c ? c.cost : null, ties: c ? c.ties : null, valid };
  }
  function phoneticRaw(text, bundle, rank) {
    const rec = findPhoneticRecord(text, bundle);
    if (!rec) return { available: false, record_found: false, lookup_normalized: normalizeMatchText(text), raw_method: 'record_unavailable', raw_qid: null, reason_code: 'record_unavailable' };
    const ch = rawChannel(rec, 'char'), so = rawChannel(rec, 'sound');
    const chq = ch && ch.valid ? getQuestion(bundle, ch.qid) : null, soq = so && so.valid ? getQuestion(bundle, so.qid) : null;
    let rawMethod = 'abstain', rawQid = null, reason = 'no_valid_channel', changedFromChar = false;
    if (ch.valid && so.valid && chq && soq) {
      if (chq.answer_id === soq.answer_id) { rawMethod = 'char'; rawQid = ch.qid; reason = ch.qid === so.qid ? 'both_valid_same_candidate_char_preferred' : 'both_valid_same_answer_char_preferred'; }
      else { rawMethod = 'abstain_answer_conflict'; reason = 'both_valid_channels_disagree_on_official_answer'; }
    } else if (ch.valid && chq) { rawMethod = 'char'; rawQid = ch.qid; reason = 'char_valid'; }
    else if (so.valid && soq) { rawMethod = 'sound'; rawQid = so.qid; reason = 'sound_fallback_after_char_not_valid'; changedFromChar = true; }
    else if ((ch.ties > 1 && ch.cost <= THRESHOLD_COST) || (so.ties > 1 && so.cost <= THRESHOLD_COST)) reason = 'channel_ties_ambiguous';
    else reason = 'both_channels_low_or_abstain';
    let change = { changed_from_char_baseline: false, kind: 'none_available', text_zh: '无可用的冻结近音记录；不能声称已做近音增强。' };
    if (rawQid) {
      const cq = rank.candidates.length ? rank.candidates[0] : null;
      if (!cq) change = { changed_from_char_baseline: true, kind: 'char_unavailable', text_zh: '原字符无候选；近音记录给出候选，仍须防御与显式确认。' };
      else if (rawQid === cq.qid) change = { changed_from_char_baseline: false, kind: 'same_as_char', text_zh: '近音影子与字符首候选相同：' + rawQid + '。' };
      else if (rawMethod === 'sound') change = { changed_from_char_baseline: true, kind: 'sound_recovered_different_from_char', text_zh: '改变：字符通道不满足阈值/唯一性，切换到预生成近音通道候选；原字符首候选 ' + cq.qid + ' 仅供并排对照。' };
      else change = { changed_from_char_baseline: true, kind: 'char_channel_selected_different_from_distance_top1', text_zh: '字符字段已按 Q/gate 规则选为候选 ' + rawQid + '；独立重算的字符距离首项为 ' + cq.qid + '，两者并排显示。' };
    }
    return { available: true, record_found: true, lookup_normalized: rank.normalized, record_text: rec.text, raw_method: rawMethod, raw_qid: rawQid, reason_code: reason, reason_zh: change.text_zh,
      change, char_channel: { ...ch, answer_id: chq ? chq.answer_id : null, intent: chq ? chq.intent : null, topic: chq ? chq.topic : null, text: chq ? chq.text : null },
      sound_channel: { ...so, answer_id: soq ? soq.answer_id : null, intent: soq ? soq.intent : null, topic: soq ? soq.topic : null, text: soq ? soq.text : null } };
  }
  function keywordRecall(text, bundle) {
    let comp = regMaps.get(bundle); if (!comp) { comp = (bundle.keyword_rules || []).map(r => ({ ...r, re: new RegExp(r.regex, 'i') })); regMaps.set(bundle, comp); }
    const lower = (text == null ? '' : String(text)).toLowerCase().replace(/[\u2018\u2019]/g, "'").replace(/\s+/g, ' ').trim();
    const matched = comp.filter(r => r.re.test(lower));
    const matched_rule_ids = matched.map(r => r.rule_id).sort();
    if (!matched.length) return { status: 'no_match', matched_rule_ids, matched_intents: [], candidate: null, guard_hits: [] };
    const maxPriority = Math.max(...matched.map(r => r.priority));
    const top = matched.filter(r => r.priority === maxPriority);
    const intents = Array.from(new Set(top.map(r => r.intent))).sort();
    const matched_intents = Array.from(new Set(matched.map(r => r.intent))).sort();
    if (intents.length !== 1) return { status: 'ambiguous_intent', matched_rule_ids, matched_intents, top_priority: maxPriority, candidate: null, guard_hits: [] };
    const intent = intents[0];
    const choices = (bundle.questions || []).filter(q => q.intent === intent).map(q => { const norm = normalizeMatchText(text); const d = myersDistance(q.match_text, norm), m = Math.max(q.match_len, norm.length); return { q, d, m, cost: d / m, defense: candidateDefense(text, q, bundle) }; });
    choices.sort((a,b) => { const v = a.d*b.m - b.d*a.m; if (v !== 0) return v; return a.q.qid < b.q.qid ? -1 : 1; });
    const passing = choices.filter(x => x.defense.hits.length === 0);
    if (!passing.length) return { status: 'blocked_by_guard', matched_rule_ids, matched_intents, top_priority: maxPriority, intent, candidate: null, guard_hits: choices.length ? choices[0].defense.hits : ['no_question'], nearest_qid: choices.length ? choices[0].q.qid : null };
    const best = passing[0];
    const ties = passing.filter(x => x.d*best.m === best.d*x.m);
    const distinctAnswers = Array.from(new Set(ties.map(x => x.q.answer_id)));
    if (distinctAnswers.length > 1) return { status: 'tie_ambiguous_within_intent', matched_rule_ids, matched_intents, top_priority: maxPriority, intent, candidate: null, guard_hits: [] };
    return { status: 'candidate', matched_rule_ids, matched_intents, top_priority: maxPriority, intent, candidate: { qid: best.q.qid, text: best.q.text, topic: best.q.topic, intent, answer_id: best.q.answer_id, distance: best.d, max_len: best.m, cost: best.cost, similarity: 1 - best.cost, source: 'keyword_recall_advisory' }, compatible_question_count: passing.length, guard_hits: [] };
  }
  function decideFromHits(hits, order) { for (const code of order) if (hits.includes(code)) return code; return 'confirm_candidate'; }
  function analyzeTranscript(text, bundle, opts) {
    const raw = text == null ? '' : String(text);
    const mode = typeof opts === 'string' ? opts : ((opts && opts.mode) || 'char');
    if (!MATCHER_MODES.includes(mode)) throw new TransitionError('unknown_matcher_mode', 'Unknown matcher mode: ' + mode);
    const order = (bundle.guard_order && bundle.guard_order.length ? bundle.guard_order : GUARD_ORDER);
    const full = rankCandidates(raw, bundle);
    const phraw = phoneticRaw(raw, bundle, full);
    const recall = keywordRecall(raw, bundle);
    const hits = []; let defense = null, proposed = null, proposal_origin = 'none', detail = {};
    if (!full.normalized.length) hits.push('empty_input');
    if (mode === 'char' || (mode === 'phonetic' && !phraw.available)) {
      if (full.normalized.length) {
        if (full.tie) hits.push('tie_ambiguous');
        if (full.best_distance > THRESHOLD_COST * full.best_max_len) hits.push('low_similarity');
        const q = getQuestion(bundle, full.candidates[0].qid);
        defense = candidateDefense(raw, q, bundle); hits.push(...defense.hits);
        if (!hits.length) { proposed = q.qid; proposal_origin = 'char_distance_top1'; }
      }
      detail = { mode_effected: mode === 'phonetic' ? 'char_fallback_no_phonetic_record' : 'char_baseline', phonetic_record_used_for_routing: false };
    } else {
      // phonetic shadow: if no channel is valid, classify tie vs low from raw metadata and ordering.
      if (phraw.raw_qid) {
        const q = getQuestion(bundle, phraw.raw_qid);
        defense = candidateDefense(raw, q, bundle); hits.push(...defense.hits);
        if (!hits.length) { proposed = q.qid; proposal_origin = phraw.raw_method === 'sound' ? 'phonetic_sound_channel_fallback' : 'phonetic_gate_char_channel'; }
      } else {
        const charTie = phraw.char_channel && phraw.char_channel.ties > 1 && phraw.char_channel.cost <= THRESHOLD_COST;
        const soundTie = phraw.sound_channel && phraw.sound_channel.ties > 1 && phraw.sound_channel.cost <= THRESHOLD_COST;
        if (full.normalized.length) {
          if (full.tie || charTie || soundTie || phraw.raw_method === 'abstain_answer_conflict') hits.push('tie_ambiguous');
          else hits.push('low_similarity');
          const q = getQuestion(bundle, full.candidates[0].qid);
          const def = candidateDefense(raw, q, bundle); detail.nearest_char_defense_hits = def.hits;
        }
      }
      detail = { ...detail, mode_effected: 'phonetic_enhanced_shadow', phonetic_record_used_for_routing: true, raw_method: phraw.raw_method, raw_qid: phraw.raw_qid, reason_code: phraw.reason_code };
    }
    const decision_code = decideFromHits(hits, order);
    if (decision_code !== 'confirm_candidate') proposed = null;
    if (recall.candidate) { const pq = proposed ? getQuestion(bundle, proposed) : null; recall.primary_comparison = pq ? { primary_qid: pq.qid, relation: pq.answer_id === recall.candidate.answer_id ? 'same_official_answer_as_primary' : 'different_answer_from_primary_warning', note: pq.answer_id === recall.candidate.answer_id ? '与主路候选同答，不是新证据。' : '与主路候选不同答：仅独立建议，未自动路由；需人工改选与再确认。' } : { primary_qid: null, relation: 'no_primary_candidate_fallback', note: '主路未给候选；关键词建议仍需人工改选与确认。' }; }
    const guards = { hits, threshold_cost: THRESHOLD_COST, candidate_topic: defense ? (getQuestion(bundle, proposed || (mode === 'phonetic' && phraw.raw_qid) || full.candidates[0]?.qid)?.topic || null) : (full.candidates[0]?.topic || null), negation: defense ? defense.negation : null, polarity: defense ? defense.polarity : null, question_type: defense ? defense.question_type : null, theme_conflict_cues: defense ? defense.theme_conflict_cues : [], note: 'Non-probabilistic lexical defenses + exact edit threshold. Any hit requires clarify/retry; no direct answer.' };
    if (decision_code !== 'confirm_candidate' && !hits.length) hits.push('invalid_unknown');
    return { matcher_mode: mode, ranking: { ...full, mode }, phonetic: phraw, guards, decision_code, proposed_qid: proposed, proposal_origin, keyword_recall: recall, decision_detail: detail };
  }
  function initialState(bundle, opts) {
    opts = opts || {};
    const mode = MATCHER_MODES.includes(opts.matcher_mode) ? opts.matcher_mode : 'char';
    return { schema: STATE_SCHEMA, core_version: CORE_VERSION, session_id: opts.session_id || ('sim-' + Date.now().toString(36)), matcher_mode: mode,
      phase: 'idle', transcript: null, transcript_source: null, normalized_transcript: null, proposed_qid: null, confirmed_qid: null, proposal_origin: null,
      ranking: null, guards: null, phonetic: null, keyword_recall: null, decision_code: null, decision_detail: null, answer: null, rejected_qids: [], counts: { receive_transcript: 0, candidate_selected: 0, confirm_yes: 0, confirm_no: 0, reset: 0, play_requested: 0, playback_finished: 0, playback_failed: 0, audio_integrity_failed: 0, matcher_switches: 0 }, timings: { asr_ms: null, retrieval_ms: null }, last_error: null, seq: 0 };
  }
  function applyAnalysis(s, a) {
    s.ranking = a.ranking; s.guards = a.guards; s.phonetic = a.phonetic; s.keyword_recall = a.keyword_recall; s.decision_code = a.decision_code; s.decision_detail = a.decision_detail;
    s.proposed_qid = a.proposed_qid; s.proposal_origin = a.proposal_origin; s.confirmed_qid = null; s.answer = null; s.rejected_qids = [];
    s.phase = a.decision_code === 'confirm_candidate' ? 'confirm_pending' : 'clarify'; s.last_error = null;
  }
  function step(state, action, bundle) {
    if (!state || state.schema !== STATE_SCHEMA) throw new TransitionError('invalid_state', 'Unknown or missing state schema');
    if (!action || typeof action.type !== 'string') throw new TransitionError('invalid_action', 'Action type is required');
    const s = clone(state); const from = s.phase; let effect = null;
    function deny(code, message) { throw new TransitionError(code, message); }
    function allowed(phases) { if (!phases.includes(from)) deny('invalid_transition', 'Action ' + action.type + ' is not allowed from phase ' + from); }
    switch (action.type) {
      case 'receive_transcript': {
        allowed(['idle', 'clarify', 'rejected', 'confirm_pending', 'answer_ready', 'completed']);
        if (typeof action.transcript !== 'string') deny('invalid_transcript', 'transcript must be a string');
        if (action.transcript.length > 100000) deny('transcript_too_long', 'transcript exceeds demo guard of 100000 chars');
        if (!TRANSCRIPT_SOURCES.includes(action.source)) deny('invalid_source', 'Unknown transcript source');
        if (action.matcher_mode !== undefined && !MATCHER_MODES.includes(action.matcher_mode)) deny('unknown_matcher_mode', 'Unknown matcher mode');
        if (action.matcher_mode !== undefined) s.matcher_mode = action.matcher_mode;
        const a = analyzeTranscript(action.transcript, bundle, { mode: s.matcher_mode });
        s.transcript = action.transcript; s.transcript_source = action.source; s.normalized_transcript = a.ranking.normalized;
        applyAnalysis(s, a);
        s.timings = { asr_ms: (Number.isFinite(action.asr_ms) && action.asr_ms >= 0) ? action.asr_ms : null, retrieval_ms: (Number.isFinite(action.retrieval_ms) && action.retrieval_ms >= 0) ? action.retrieval_ms : null };
        s.counts.receive_transcript++; break;
      }
      case 'set_matcher_mode': {
        allowed(['idle', 'clarify', 'rejected', 'confirm_pending', 'answer_ready', 'completed']);
        if (!MATCHER_MODES.includes(action.mode)) deny('unknown_matcher_mode', 'Unknown matcher mode');
        s.matcher_mode = action.mode; s.counts.matcher_switches++;
        if (s.transcript != null) { const a = analyzeTranscript(s.transcript, bundle, { mode: s.matcher_mode }); applyAnalysis(s, a); s.timings.retrieval_ms = (Number.isFinite(action.retrieval_ms) && action.retrieval_ms >= 0) ? action.retrieval_ms : null; }
        break;
      }
      case 'select_candidate': {
        allowed(['confirm_pending', 'clarify', 'rejected']);
        if (!s.ranking) deny('invalid_transition', 'No ranking exists for selecting a candidate');
        if (typeof action.qid !== 'string') deny('unknown_candidate', 'Candidate qid is required');
        const inTop3 = s.ranking.candidates.some(c => c.qid === action.qid);
        const isRecallCandidate = !!(s.keyword_recall && s.keyword_recall.status === 'candidate' && s.keyword_recall.candidate && s.keyword_recall.candidate.qid === action.qid);
        // The same qid can be both a top3 candidate and an advisory recall candidate. The UI passes which control was clicked; direct API callers may omit it, in which case top3 is the unambiguous default label.
        let byRecall;
        if (action.selection_channel !== undefined && action.selection_channel !== null) {
          if (action.selection_channel !== 'top3' && action.selection_channel !== 'recall') deny('unknown_selection_channel', 'selection_channel must be top3 or recall');
          if (action.selection_channel === 'top3' && !inTop3) deny('unknown_candidate', 'Candidate is not among displayed top3');
          if (action.selection_channel === 'recall' && !isRecallCandidate) deny('unknown_candidate', 'Candidate is not the displayed advisory recall candidate');
          byRecall = action.selection_channel === 'recall';
        } else {
          byRecall = !inTop3 && isRecallCandidate;
          if (!inTop3 && !byRecall) deny('unknown_candidate', 'Candidate is not among displayed top3 or recall candidate');
        }
        s.phase = 'confirm_pending'; s.proposed_qid = action.qid; s.confirmed_qid = null; s.answer = null; s.proposal_origin = byRecall ? 'manual_keyword_recall_selection' : 'manual_top3_selection';
        s.decision_code = byRecall ? 'manual_keyword_recall_selection' : 'manual_top3_selection'; s.last_error = null; s.counts.candidate_selected++; break;
      }
      case 'confirm_yes': {
        allowed(['confirm_pending']);
        if (!s.proposed_qid) deny('invalid_transition', 'No proposed question exists');
        const q = getQuestion(bundle, s.proposed_qid); const a = getAnswerForQid(bundle, s.proposed_qid);
        if (!q || !a) deny('answer_not_found', 'Official cached answer is unavailable for proposed qid');
        s.confirmed_qid = q.qid; s.answer = clone(a); s.phase = 'answer_ready'; s.last_error = null; s.counts.confirm_yes++; break;
      }
      case 'confirm_no': {
        allowed(['confirm_pending']);
        if (s.proposed_qid) s.rejected_qids.push(s.proposed_qid);
        s.proposed_qid = null; s.confirmed_qid = null; s.answer = null; s.phase = 'rejected'; s.last_error = null; s.counts.confirm_no++; break;
      }
      case 'reset_input': {
        allowed(['idle', 'clarify', 'rejected', 'confirm_pending', 'answer_ready', 'completed']);
        s.phase = 'idle'; s.transcript = null; s.transcript_source = null; s.normalized_transcript = null; s.proposed_qid = null; s.confirmed_qid = null; s.proposal_origin = null;
        s.ranking = null; s.guards = null; s.phonetic = null; s.keyword_recall = null; s.decision_code = null; s.decision_detail = null; s.answer = null; s.rejected_qids = []; s.timings = { asr_ms: null, retrieval_ms: null }; s.last_error = null; s.counts.reset++; break;
      }
      case 'play_requested': {
        allowed(['answer_ready']);
        if (!s.answer) deny('invalid_transition', 'No confirmed answer exists');
        s.phase = 'playing'; s.last_error = null; s.counts.play_requested++;
        effect = { type: 'play_answer', answer_id: s.answer.answer_id, wav_rel: s.answer.wav_rel, wav_sha256: s.answer.wav_sha256, wav_bytes: s.answer.wav_bytes, auto_play: false, requires_user_click: true }; break;
      }
      case 'playback_finished': { allowed(['playing']); s.phase = 'completed'; s.last_error = null; s.counts.playback_finished++; break; }
      case 'playback_failed': { allowed(['playing']); s.phase = 'answer_ready'; s.last_error = { code: (typeof action.code === 'string' && action.code) || 'playback_failed', message: String(action.message || 'Audio playback failed; manual retry remains possible').slice(0, 500) }; s.counts.playback_failed++; break; }
      case 'audio_integrity_failed': { allowed(['answer_ready']); s.last_error = { code: (typeof action.code === 'string' && action.code) || 'audio_integrity_failed', message: String(action.message || 'Audio integrity failed before play request; no playback requested').slice(0, 500) }; s.counts.audio_integrity_failed++; break; }
      default: deny('unknown_action', 'Unknown action type: ' + action.type);
    }
    s.seq = state.seq + 1;
    return { state: s, effect, from_phase: from, to_phase: s.phase };
  }
  return { CORE_VERSION, STATE_SCHEMA, EVENT_SCHEMA, MATCHER_MODES, GUARD_ORDER, TRANSCRIPT_SOURCES, THRESHOLD_COST, TransitionError, normalizeMatchText, myersDistance, tokenize, negationCues, themeConflict, emotionPolarity, questionType, rankCandidates, candidateDefense, findPhoneticRecord, phoneticRaw, keywordRecall, analyzeTranscript, initialState, step, getQuestion, getAnswerForQid };
});