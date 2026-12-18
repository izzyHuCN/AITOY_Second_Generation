/* 035 Harness-D — local-only PC research replay UI.
   Default: precomputed blind transcripts. Microphone and answer playback require explicit clicks.
   Raw microphone audio stays in browser memory and is not written to disk or sent off loopback. */
(function () {
'use strict';

const B = window.AITOY035_DATA;
const core = window.AITOY035_CORE;
if (!B || !core) {
  document.body.textContent = '缺少本地 data.js 或 core.js。请用 START_035.cmd 启动。';
  return;
}
const $ = function (id) { return document.getElementById(id); };
const deepClone = function (x) { return JSON.parse(JSON.stringify(x)); };
const round1 = function (x) { return Math.round(x * 10) / 10; };
const round3 = function (x) { return Math.round(x * 1000) / 1000; };

const SYNTHETIC_PRESETS = [
  { id: 'empty', label: '空输入 — 仅空白和标点', text: '   ...   ', expect: 'empty_input' },
  { id: 'tie', label: '平局 — How can fish breathe underwater?', text: 'How can fish breathe underwater?', expect: 'tie_ambiguous' },
  { id: 'low', label: "低分 — I've used that.", text: "I've used that.", expect: 'low_similarity' },
  { id: 'neg', label: '否定 — What if they say I can play?', text: 'What if they say I can play?', expect: 'negation_mismatch' },
  { id: 'theme', label: '主题 — What fish should I wear on Halloween?', text: 'What fish should I wear on Halloween?', expect: 'theme_conflict' },
  { id: 'polarity', label: "情绪反转 — I'm sad about what happened.", text: "I'm sad about what happened.", expect: 'polarity_mismatch' },
  { id: 'qtype', label: '问题类型冲突 — Why is it the same every year?', text: 'Why is it the same every year?', expect: 'question_type_mismatch' },
  { id: 'phonetic_recover', label: '近音影子对照 — How does life happen?（033 预生成 Whisper 文本，文本探针，不是新 ASR）', text: 'How does life happen?', expect: 'low_similarity', source: 'precomputed_blind_transcript_033', display_only_mode_probe: true }
];

const SOURCE_ZH = {
  precomputed_blind_transcript_033: '033 预生成盲转写（本次仅载入文本，未重跑 ASR）',
  synthetic_text_test: '内部合成边界文本（非录音、非 ASR、非真人）',
  local_whisper_replay: '本机 Whisper 重转写（锁定预录样例）',
  live_microphone: '本机 Whisper 新转写（本页显式开麦）'
};
const DECISION_TITLE = {
  empty_input: '空输入 → 请重说或换一句；不会猜。',
  tie_ambiguous: '平局 → 前几名无法唯一确定；先澄清，不自动挑一个。',
  low_similarity: '低分 / 字符距离太远 → 先澄清或重说，不硬答。',
  negation_mismatch: '否定线索不一致 → 先澄清或重说，不把否定听成肯定。',
  polarity_mismatch: '情绪方向反转 → 先澄清或重说，不把难过当成开心。',
  question_type_mismatch: '问题类型冲突 → 先澄清或重说，不把是非题改成问原因。',
  theme_conflict: '主题线索冲突 → 先澄清或重说，不把别的主题套过来。'
};
const COUNT_LABELS = [
  ['receive_transcript', '转写'], ['confirm_yes', '确认是'], ['confirm_no', '确认否'],
  ['candidate_selected', '人工改选'], ['play_requested', '播放请求'], ['playback_finished', '播放结束'],
  ['audio_integrity_failed', '校验失败'], ['playback_failed', '播放失败'], ['reset', '重置']
];

const sampleById = {};
B.samples.forEach(function (s) { sampleById[s.sample_id] = s; });

let sessionId = 'pc035-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 8);
let state = null;
let events = [];
let busy = false;
let busyMessage = '';
let uiErrorMsg = '';
let playMessage = '';
let micMessage = '麦克风未开启。';
let currentSampleId = null;
let lastBackend = null;
let audio = null;
let audioUrl = null;
let mic = null;

function addInitEvent() {
  events.push({
    schema: core.EVENT_SCHEMA, log_no: events.length, at: new Date().toISOString(),
    driver: 'local_pc_demo_ui', acceptance_claimed: false, training_readable: false,
    session_id: sessionId, state_seq: state.seq, action: { type: 'init' }, effect: null,
    from_phase: null, to_phase: state.phase, state: deepClone(state)
  });
}

function dispatch(action, extraEvent) {
  let out;
  try {
    out = core.step(state, action, B);
  } catch (err) {
    uiErrorMsg = '内部状态转移被拒：' + (err.code || 'error') + ' ' + (err.message || String(err));
    render();
    return null;
  }
  state = out.state;
  const ev = {
    schema: core.EVENT_SCHEMA, log_no: events.length, at: new Date().toISOString(),
    driver: 'local_pc_demo_ui', acceptance_claimed: false, training_readable: false,
    session_id: sessionId, state_seq: state.seq, action: deepClone(action),
    effect: out.effect || null, from_phase: out.from_phase, to_phase: out.to_phase,
    state: deepClone(state)
  };
  if (extraEvent) Object.keys(extraEvent).forEach(function (k) { ev[k] = extraEvent[k]; });
  events.push(ev);
  render();
  return out;
}

function questionFor(qid) {
  try { return core.getQuestion(B, qid); } catch (err) { return null; }
}
function qidText(qid) {
  const q = qid ? questionFor(qid) : null;
  if (!q) return '';
  return typeof q === 'string' ? q : (q.text || '');
}

function receiveTranscript(transcript, source, opts) {
  opts = opts || {};
  uiErrorMsg = '';
  playMessage = '';
  let retrievalMs = 0;
  const matcherMode = state && state.matcher_mode ? state.matcher_mode : 'char';
  try {
    const t0 = performance.now();
    core.analyzeTranscript(transcript, B, { mode: matcherMode });
    retrievalMs = performance.now() - t0;
  } catch (err) {
    uiErrorMsg = '字符距离/规则分析失败：' + (err.message || String(err));
    render();
    return null;
  }
  const action = {
    type: 'receive_transcript', transcript: transcript, source: source, matcher_mode: matcherMode,
    retrieval_ms: Number(Math.max(0, retrievalMs).toFixed(3))
  };
  if (opts.asr_ms !== undefined && opts.asr_ms !== null) action.asr_ms = opts.asr_ms;
  return dispatch(action, opts.extra || {});
}

function loadPrecomputedSample(isInitial) {
  if (!isInitial && (busy || mic || state.phase === 'playing')) return null;
  const sid = $('sampleSelect').value;
  const sample = sampleById[sid];
  if (!sample) return null;
  lastBackend = null;
  currentSampleId = sid;
  uiErrorMsg = '';
  playMessage = '';
  return receiveTranscript(sample.transcript_precomputed, 'precomputed_blind_transcript_033', {
    extra: {
      sample_id: sid, asr_reused_from_033: true, asr_measured_this_request: false
    }
  });
}

function selectCandidate(qid, selectionChannel) {
  if (busy || mic || state.phase === 'playing') return;
  uiErrorMsg = '';
  playMessage = '';
  const action = { type: 'select_candidate', qid: qid };
  if (selectionChannel === 'top3' || selectionChannel === 'recall') action.selection_channel = selectionChannel;
  dispatch(action);
}

function confirmYes() {
  if (busy || mic || state.phase !== 'confirm_pending') return;
  uiErrorMsg = '';
  playMessage = '';
  dispatch({ type: 'confirm_yes' });
}

function confirmNo() {
  if (busy || mic || state.phase !== 'confirm_pending') return;
  uiErrorMsg = '';
  playMessage = '';
  dispatch({ type: 'confirm_no' });
}

function resetInput() {
  if (busy || mic || state.phase === 'playing') return;
  cleanupAudio();
  lastBackend = null;
  currentSampleId = null;
  uiErrorMsg = '';
  playMessage = '';
  dispatch({ type: 'reset_input' });
}

function runSynthetic() {
  if (busy || mic || state.phase === 'playing') return;
  const id = $('syntheticSelect').value;
  const preset = SYNTHETIC_PRESETS.find(function (p) { return p.id === id; });
  if (!preset) return;
  lastBackend = null;
  currentSampleId = null;
  playMessage = '';
  receiveTranscript(preset.text, preset.source || 'synthetic_text_test', {
    extra: { synthetic_preset_id: preset.id, synthetic_not_audio: !preset.source, text_probe_only: true, mode_probe_only: !!preset.display_only_mode_probe }
  });
}

async function sha256Hex(arrayBuffer) {
  const digest = await crypto.subtle.digest('SHA-256', arrayBuffer);
  return Array.from(new Uint8Array(digest)).map(function (b) { return b.toString(16).padStart(2, '0'); }).join('');
}

async function postWav(arrayBuffer) {
  let response;
  try {
    response = await fetch('/api/transcribe', {
      method: 'POST', cache: 'no-store', headers: { 'Content-Type': 'audio/wav' }, body: arrayBuffer
    });
  } catch (err) {
    const e = new Error('无法连接本机 Python 服务；请用 START_035.cmd 启动（' + (err.message || err) + '）');
    e.code = 'local_server_unreachable';
    throw e;
  }
  let data = null;
  try { data = await response.json(); } catch (err) { data = null; }
  if (!response.ok || !data || data.ok !== true) {
    const er = data && data.error;
    const code = (er && typeof er === 'object' && er.code) || (typeof er === 'string' && er) || ('http_' + response.status);
    const detail = [code, (er && typeof er === 'object' && er.message) || (typeof er === 'string' && er) || (data && data.message) || ''].filter(Boolean).join(': ');
    const e = new Error(detail);
    e.code = String(code);
    throw e;
  }
  return data;
}

async function localWhisperSelected() {
  if (busy || mic || state.phase === 'playing') return;
  const sid = $('sampleSelect').value;
  const sample = sampleById[sid];
  if (!sample) return;
  busy = true;
  uiErrorMsg = '';
  playMessage = '';
  busyMessage = '正在取回锁定样例并调用本机 Whisper（首次加载模型可能较慢）…';
  render();
  try {
    let response;
    try { response = await fetch(sample.wav_rel, { cache: 'no-store' }); }
    catch (err) { throw new Error('读取本地样例失败：' + (err.message || err)); }
    if (!response.ok) throw new Error('读取本地样例 HTTP ' + response.status);
    const arrayBuffer = await response.arrayBuffer();
    const digest = await sha256Hex(arrayBuffer);
    if (arrayBuffer.byteLength !== sample.wav_bytes || digest !== sample.wav_sha256) {
      throw new Error('锁定 WAV 的字节数或 SHA-256 不匹配，拒绝送入 Whisper。');
    }
    const out = await postWav(arrayBuffer);
    if (!out.input || out.input.sha256 !== digest) throw new Error('本机服务回执的输入 SHA-256 与样例不一致。');
    lastBackend = out;
    currentSampleId = sid;
    $('sampleSelect').value = sid;
    busy = false;
    busyMessage = '';
    const outStep = receiveTranscript(out.transcript, 'local_whisper_replay', {
      asr_ms: out.timing_ms && out.timing_ms.transcribe !== undefined ? out.timing_ms.transcribe : null,
      extra: {
        sample_id: sid, wav_sha256_request: digest,
        asr_backend_timing_ms: out.timing_ms || null, asr_language: out.language || null,
        asr_avg_logprob: out.avg_logprob === undefined ? null : out.avg_logprob,
        asr_no_speech_prob: out.no_speech_prob === undefined ? null : out.no_speech_prob
      }
    });
    if (!outStep) playMessage = '';
  } catch (err) {
    uiErrorMsg = '本机 Whisper 未完成：' + (err.message || String(err));
    playMessage = '';
  } finally {
    busy = false;
    busyMessage = '';
    render();
  }
}

function cleanupAudio() {
  if (audio) {
    try { audio.onended = null; audio.onerror = null; audio.pause(); } catch (err) { /* ignore */ }
  }
  if (audioUrl) {
    try { URL.revokeObjectURL(audioUrl); } catch (err) { /* ignore */ }
    audioUrl = null;
  }
  audio = null;
}

async function manualPlay() {
  if (busy || mic || state.phase !== 'answer_ready') return;
  const ans = state.answer;
  if (!ans) return;
  busy = true;
  uiErrorMsg = '';
  playMessage = '正在取回本地 WAV 并校验 SHA-256（尚未发 play_requested）…';
  render();
  let playRequested = false;
  try {
    const response = await fetch(ans.wav_rel, { cache: 'no-store' });
    if (!response.ok) throw new Error('读取缓存 WAV HTTP ' + response.status);
    const arrayBuffer = await response.arrayBuffer();
    const digest = await sha256Hex(arrayBuffer);
    if (arrayBuffer.byteLength !== ans.wav_bytes || digest !== ans.wav_sha256) {
      const e = new Error('缓存 WAV 大小或 SHA-256 不匹配；不会播放。');
      e.code = 'injected_or_corrupt_wav_integrity_mismatch';
      throw e;
    }
    // Integrity verified before any playback request event.
    const out = dispatch({ type: 'play_requested' }, {
      client_integrity: { verified_before_play_request: true, actual_wav_sha256: digest, actual_wav_bytes: arrayBuffer.byteLength }
    });
    if (!out || !out.effect || out.effect.type !== 'play_answer') {
      throw new Error('状态机没有返回 play_answer 效果。');
    }
    playRequested = true;
    playMessage = 'SHA-256 通过。已发 play_requested，正在等待浏览器音频 ended…';
    render();
    const blobUrl = URL.createObjectURL(new Blob([arrayBuffer], { type: 'audio/wav' }));
    audioUrl = blobUrl;
    const player = new Audio();
    audio = player;
    await new Promise(function (resolve, reject) {
      player.onended = function () { resolve('ended'); };
      player.onerror = function () { const e = new Error('浏览器音频元素报 error。'); e.code = 'audio_element_error'; reject(e); };
      player.src = blobUrl;
      let p;
      try { p = player.play(); } catch (err) { reject(err); return; }
      if (p && typeof p.catch === 'function') p.catch(reject);
    });
    cleanupAudio();
    if (state.phase === 'playing') {
      dispatch({ type: 'playback_finished' }, { browser_audio_event: 'ended', not_board_acceptance: true });
      playMessage = '播放结束：只表示浏览器音频 ended；不是板端或声学验收。';
    }
  } catch (err) {
    cleanupAudio();
    if (playRequested && state.phase === 'playing') {
      const code = err.code || 'web_audio_playback_error';
      dispatch({ type: 'playback_failed', code: code, message: String(err.message || err) }, { browser_audio_event: 'error' });
      playMessage = '播放失败：回到 answer_ready，可人工重试；不会自动重播。';
    } else if (state.phase === 'answer_ready') {
      const code = err.code || 'web_audio_fetch_or_hash_error';
      dispatch({ type: 'audio_integrity_failed', code: code, message: String(err.message || err) });
      playMessage = '校验/取回失败：未发 play_requested，也没播放；可人工重试。';
    }
  } finally {
    busy = false;
    playMessage = playMessage || '';
    render();
  }
}

function resampleLinear(samples, inputRate, outputRate) {
  if (inputRate === outputRate) return samples;
  const ratio = inputRate / outputRate;
  const outLength = Math.max(1, Math.round(samples.length / ratio));
  const out = new Float32Array(outLength);
  for (let i = 0; i < outLength; i++) {
    const pos = i * ratio;
    const lo = Math.min(samples.length - 1, Math.floor(pos));
    const hi = Math.min(samples.length - 1, lo + 1);
    const f = pos - lo;
    out[i] = samples[lo] * (1 - f) + samples[hi] * f;
  }
  return out;
}

function encodePcm16Wav(floatSamples, sampleRate) {
  const n = floatSamples.length;
  const buf = new ArrayBuffer(44 + n * 2);
  const view = new DataView(buf);
  function str(off, s) { for (let i = 0; i < s.length; i++) view.setUint8(off + i, s.charCodeAt(i)); }
  str(0, 'RIFF'); view.setUint32(4, 36 + n * 2, true); str(8, 'WAVE'); str(12, 'fmt ');
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true); view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true); view.setUint16(34, 16, true); str(36, 'data'); view.setUint32(40, n * 2, true);
  for (let i = 0; i < n; i++) {
    const s = Math.max(-1, Math.min(1, floatSamples[i]));
    view.setInt16(44 + i * 2, s < 0 ? Math.round(s * 32768) : Math.round(s * 32767), true);
  }
  return buf;
}


async function startMic() {
  if (busy || mic || state.phase === 'playing') return;
  busy = true;
  uiErrorMsg = '';
  busyMessage = '等待浏览器麦克风权限（只有你点击后才请求）…';
  micMessage = '正在请求麦克风权限…';
  render();
  let stream = null;
  let ctx = null;
  try {
    if (!navigator.mediaDevices || typeof navigator.mediaDevices.getUserMedia !== 'function') {
      throw new Error('此浏览器没有 getUserMedia；请用本机 Chrome/Edge 通过 START_035.cmd 打开的地址。');
    }
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: false, noiseSuppression: false, autoGainControl: false }
    });
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) throw new Error('此浏览器不支持 AudioContext。');
    try { ctx = new AC({ sampleRate: 16000 }); } catch (err) { ctx = new AC(); }
    if (ctx.state === 'suspended') await ctx.resume();
    const source = ctx.createMediaStreamSource(stream);
    const proc = ctx.createScriptProcessor(4096, 1, 1);
    const gain = ctx.createGain();
    gain.gain.value = 0;
    const m = {
      stream: stream, ctx: ctx, source: source, processor: proc, gain: gain,
      chunks: [], frames: 0, rate: ctx.sampleRate, startedAt: performance.now(), timer: null, finishing: false
    };
    proc.onaudioprocess = function (ev) {
      if (mic !== m) return;
      const input = ev.inputBuffer.getChannelData(0);
      const copy = new Float32Array(input.length);
      copy.set(input);
      m.chunks.push(copy);
      m.frames += copy.length;
      const elapsed = performance.now() - m.startedAt;
      micMessage = '正在录音… ' + (Math.min(10000, elapsed) / 1000).toFixed(1) + ' / 10 秒（原音仅内存）';
      $('micStatus').textContent = micMessage;
      if (elapsed >= 10000) { finishMic(m, true); }
    };
    source.connect(proc);
    proc.connect(gain);
    gain.connect(ctx.destination);
    mic = m;
    micMessage = '正在录音… 0.0 / 10 秒（原音仅内存；再次点击下方停止并转写）';
    m.timer = setTimeout(function () { if (mic === m) finishMic(m, true); }, 10050);
  } catch (err) {
    if (stream) { try { stream.getTracks().forEach(function (t) { t.stop(); }); } catch (e) { /* ignore */ } }
    if (ctx) { try { await ctx.close(); } catch (e) { /* ignore */ } }
    mic = null;
    micMessage = '麦克风未开启：' + (err && err.name ? err.name + ' — ' : '') + (err.message || String(err));
  } finally {
    busy = false;
    busyMessage = '';
    render();
  }
}

async function finishMic(m, autoStopped) {
  if (!m || mic !== m || m.finishing) return;
  m.finishing = true;
  clearTimeout(m.timer);
  try { m.processor.onaudioprocess = null; } catch (err) { /* ignore */ }
  try { m.source.disconnect(); m.processor.disconnect(); m.gain.disconnect(); } catch (err) { /* ignore */ }
  try { m.stream.getTracks().forEach(function (t) { t.stop(); }); } catch (err) { /* ignore */ }
  mic = null;
  let total = 0;
  for (let i = 0; i < m.chunks.length; i++) total += m.chunks[i].length;
  const all = new Float32Array(total);
  let offset = 0;
  for (let i = 0; i < m.chunks.length; i++) { all.set(m.chunks[i], offset); offset += m.chunks[i].length; }
  m.chunks.forEach(function (c) { c.fill(0); });
  m.chunks = [];
  try { await m.ctx.close(); } catch (err) { /* ignore */ }
  if (total === 0) {
    micMessage = '没有采到音频；本次未发送给 Whisper。请重新开始。';
    render();
    return;
  }
  let samples = all.length > 160000 ? all.subarray(0, 160000) : all;
  const sourceRate = m.rate;
  const duration = samples.length / 16000;
  if (autoStopped) micMessage = '达到 10 秒上限，已自动停止并送入本机 Whisper…';
  else micMessage = '已停止。正在把 ' + duration.toFixed(2) + ' s 内存音频发往本机 Whisper…';
  busy = true;
  busyMessage = '正在本机 Whisper 转写显式开麦音频（' + duration.toFixed(2) + ' s）…';
  render();
  try {
    samples = resampleLinear(samples, sourceRate, 16000);
    if (samples.length > 160000) samples = samples.subarray(0, 160000);
    const wav = encodePcm16Wav(samples, 16000);
    const out = await postWav(wav);
    const outRate = out.input && out.input.sample_rate;
    if (outRate !== 16000) throw new Error('本机服务返回的采样率不是 16000。');
    lastBackend = out;
    currentSampleId = null;
    busy = false;
    busyMessage = '';
    micMessage = '录音已停止并完成本机转写；浏览器内存缓冲已丢弃，原音不落盘。';
    receiveTranscript(out.transcript, 'live_microphone', {
      asr_ms: out.timing_ms && out.timing_ms.transcribe !== undefined ? out.timing_ms.transcribe : null,
      extra: {
        microphone_duration_ms: Math.round(duration * 1000), microphone_source_rate: sourceRate,
        microphone_auto_stopped: !!autoStopped, mic_input_sha256: out.input && out.input.sha256 || null,
        asr_backend_timing_ms: out.timing_ms || null, asr_language: out.language || null,
        asr_avg_logprob: out.avg_logprob === undefined ? null : out.avg_logprob,
        asr_no_speech_prob: out.no_speech_prob === undefined ? null : out.no_speech_prob,
        raw_audio_persisted: false
      }
    });
  } catch (err) {
    uiErrorMsg = '显式开麦转写失败：' + (err.message || String(err));
    micMessage = '录音已停止；转写失败，没有状态推进。';
  } finally {
    busy = false;
    busyMessage = '';
    render();
  }
}

function setMatcherMode(mode) {
  if (busy || mic || state.phase === 'playing') return;
  if (state.matcher_mode === mode) return;
  cleanupAudio();
  uiErrorMsg = '';
  playMessage = '';
  let ms = null;
  if (state.transcript !== null) {
    try {
      const t0 = performance.now();
      core.analyzeTranscript(state.transcript, B, { mode: mode });
      ms = Number((performance.now() - t0).toFixed(3));
    } catch (err) {
      uiErrorMsg = '模式重算失败：' + (err.message || String(err));
      render();
      return;
    }
  }
  const action = { type: 'set_matcher_mode', mode: mode };
  if (ms !== null) action.retrieval_ms = ms;
  dispatch(action);
}

function renderMode() {
  const mode = state.matcher_mode || 'char';
  const c = $('modeCharBtn'), p = $('modePhoneticBtn');
  c.setAttribute('aria-pressed', mode === 'char' ? 'true' : 'false');
  p.setAttribute('aria-pressed', mode === 'phonetic' ? 'true' : 'false');
  $('modeSummary').textContent = '当前：' + (mode === 'phonetic' ? '近音增强影子（Q/gate.py 冻结规则，原字符优先）' : '原字符（独立字符编辑距离 top1）') + '。切换以同一段转写重算；已解锁答案清空，回到澄清或待确认，仍需重新明确确认。';
}

function guardMetric() {
  if (state.matcher_mode === 'phonetic' && state.proposed_qid && state.phonetic) {
    const method = state.phonetic.raw_method;
    const ch = method === 'sound' ? state.phonetic.sound_channel : state.phonetic.char_channel;
    if (ch && ch.valid && ch.qid === state.proposed_qid) return { cost: ch.cost, similarity: 1 - ch.cost, tie_count: ch.ties, from: method === 'sound' ? 'sound 通道' : 'char 通道' };
  }
  const r = state.ranking;
  if (r && r.best_cost !== null) return { cost: r.best_cost, similarity: r.best_similarity, tie_count: r.tie_count, from: '原字符 top1' };
  return null;
}

function renderPhonetic() {
  const ph = state.phonetic || null;
  const mode = state.matcher_mode || 'char';
  const active = mode === 'phonetic';
  const badge = $('phoneticBadge');
  const set = function (id, text) { $(id).textContent = text || '—'; };
  if (!ph || state.phase === 'idle') {
    badge.textContent = '未载入'; set('phoneticTopic', '—'); set('phoneticRaw', '—'); set('phoneticReason', '—'); set('phoneticChar', '—'); set('phoneticSound', '—'); set('phoneticCharTop1', '—');
    $('phoneticModeNote').textContent = '先载入文本。近音结果只来自 033 预生成 Whisper 文本的 1014 行 phonetic_whisper.csv；不运行新声学模型，也不是本轮新 ASR。';
    return;
  }
  const ch = ph.char_channel || {}, snd = ph.sound_channel || {};
  const fmt = function (q) {
    if (!q) return '—';
    if (q.valid) return q.qid + ' · ' + q.topic + ' · ' + q.intent + ' · cost ' + Number(q.cost).toFixed(3) + ' · ties ' + q.ties + ' · 「' + q.text + '」';
    return (q.qid || '无候选') + ' · cost ' + (q.cost === null || q.cost === undefined ? '—' : Number(q.cost).toFixed(3)) + ' · ties ' + (q.ties === undefined ? '—' : q.ties) + ' · 不满足阈值/唯一性（不给出候选正文）';
  };
  let raw = '无原始路由候选（abstain）';
  if (ph.raw_qid) raw = ph.raw_qid + '「' + qidText(ph.raw_qid) + '」 · 方法 ' + ph.raw_method + ' · ' + ph.reason_zh;
  else raw = '无原始路由候选（abstain） · ' + (ph.reason_zh || '');
  let topic = '无有效近音候选主题（不猜）';
  if (snd.valid && snd.topic) topic = snd.topic + ' / ' + snd.intent + ' · ' + snd.text;
  if (!ph.record_found) topic = '未找到预生成近音记录；当前仅回退独立字符距离。';
  badge.textContent = !active ? '原字符生效 · 近音仅展示' : (!ph.record_found ? '无记录 · 回退字符' : ('Q/gate 影子：' + ph.raw_method + (ph.raw_method === 'sound' ? ' 补回' : (ph.raw_method === 'abstain' ? ' 弃权' : ' 通道'))));
  $('phoneticModeNote').textContent = active ? '近音增强影子生效：完全按 Q/gate.py 的预生成 char/sound 通道及 0.17 阈值/唯一性作影子，原字符通道优先；仍先通过下方守卫，最后必须明确确认。' : '当前为原字符基线：以下 Q/gate.py 影子结果仅并排展示，不参与路由。切到“近音增强”才按预生成 sound 通道补回。';
  set('phoneticTopic', topic);
  set('phoneticRaw', raw);
  set('phoneticReason', (ph.change ? ph.change.text_zh : (ph.reason_zh || '—')) + (active ? '' : '（当前原字符生效，此变化未应用）'));
  set('phoneticChar', fmt(ch));
  set('phoneticSound', fmt(snd));
  const top = state.ranking && state.ranking.candidates && state.ranking.candidates[0];
  if (top) set('phoneticCharTop1', top.qid + ' · ' + top.text + ' · cost ' + Number(top.cost).toFixed(3) + ' · ties ' + state.ranking.tie_count);
  else set('phoneticCharTop1', '无字符候选');
}

function renderRecall() {
  const box = $('recallBox');
  const rec = state.keyword_recall;
  if (!rec || state.phase === 'idle') { box.hidden = true; return; }
  box.hidden = false;
  const title = $('recallStatusTitle'), qtext = $('recallCandidateText'), meta = $('recallMeta'), btn = $('recallSelectBtn');
  const allowedPhase = state.phase === 'confirm_pending' || state.phase === 'clarify' || state.phase === 'rejected';
  const cand = rec.candidate || null;
  qtext.textContent = cand ? cand.text : '';
  btn.hidden = !cand;
  if (rec.status === 'candidate' && cand) {
    title.textContent = '关键词召回：有一条建议（不自动路由，必须显式选作候选并再次确认）';
    let m = '规则 ' + (rec.matched_rule_ids || []).join(', ') + ' → 意图 ' + rec.intent + ' · ' + cand.qid + ' · ' + cand.topic + ' · cost ' + Number(cand.cost).toFixed(3) + ' · 相似度 ' + (cand.similarity * 100).toFixed(1) + '%（非概率）· 兼容问题 ' + rec.compatible_question_count + ' 个';
    if (rec.primary_comparison) m += ' · ' + rec.primary_comparison.note;
    meta.textContent = m;
    const same = state.proposed_qid === cand.qid;
    if (same) { btn.textContent = '已是当前候选（仍需确认）'; btn.disabled = blockedByUi(); }
    else if (allowedPhase && !busy && !mic) { btn.textContent = '选作候选（仍需明确确认）'; btn.disabled = false; }
    else { btn.textContent = '本状态不可改选'; btn.disabled = true; }
  } else if (rec.status === 'no_match') {
    title.textContent = '关键词召回：40 条已冻结规则未命中';
    meta.textContent = '没有额外建议。原字符/近音主路判断保持不变；不会因为无规则命中而自动答。';
    btn.disabled = true;
  } else {
    title.textContent = '关键词召回：' + rec.status + '（不给候选建议）';
    let m = '意图关键词保护性弃权。';
    if (rec.matched_rule_ids && rec.matched_rule_ids.length) m += ' 规则 ' + rec.matched_rule_ids.join(', ') + '；';
    if (rec.matched_intents && rec.matched_intents.length) m += ' 命中意图 ' + rec.matched_intents.join(', ') + '；';
    if (rec.guard_hits && rec.guard_hits.length) m += ' 守卫 ' + rec.guard_hits.join(', ') + '；';
    if (rec.nearest_qid) m += ' 最近问题 ' + rec.nearest_qid + '（未被采纳）；';
    meta.textContent = m;
    btn.disabled = true;
  }
  if (!cand) meta.textContent += ' 关键词只作建议，不替代主路、不触发确认或直答。';
}

function blockedByUi() { return busy || !!mic || state.phase === 'playing'; }

function renderControls() {
  const playing = state.phase === 'playing';
  const blocked = busy || !!mic || playing;
  ['loadSampleBtn', 'sampleWhisperBtn', 'runSyntheticBtn', 'resetInputBtn', 'startMicBtn'].forEach(function (id) {
    $(id).disabled = blocked;
  });
  $('modeCharBtn').disabled = blocked;
  $('modePhoneticBtn').disabled = blocked;
  $('stopMicBtn').disabled = !mic;
  $('confirmYesBtn').disabled = blocked || state.phase !== 'confirm_pending';
  $('confirmNoBtn').disabled = blocked || state.phase !== 'confirm_pending';
  $('playBtn').disabled = blocked || state.phase !== 'answer_ready';
  $('downloadBtn').disabled = events.length === 0;
  if (state.phase === 'playing') $('playBtn').textContent = '正在播放（等待 ended）…';
  else if (state.phase === 'completed') $('playBtn').textContent = '播放完成';
  else $('playBtn').textContent = '手动校验 SHA-256 并播放';
  $('micStatus').textContent = micMessage;
}

function renderGuard() {
  const box = $('guardBox');
  if (!state.guards || state.phase === 'idle' || state.phase === 'rejected') { box.hidden = true; return; }
  const g = state.guards;
  const hits = g.hits || [];
  const metric = guardMetric();
  const bestCost = metric ? metric.cost : null;
  const sim = metric ? metric.similarity : null;
  box.hidden = false;
  if (state.phase === 'confirm_pending' && state.decision_code === 'confirm_candidate') {
    box.className = 'callout ok';
    $('guardTitle').textContent = '规则层通过 → 进入待确认（尚未显示或播放答案）';
    const neg = g.negation || { transcript_cues: [], candidate_cues: [] };
    $('guardDetail').textContent = metric.from + ' cost ' + bestCost.toFixed(3) + ' ≤ ' + g.threshold_cost + '（相似度 = 1 - cost = ' + (sim * 100).toFixed(1) + '%，非概率）；否定线索存在性一致 [' + (neg.candidate_cues || []).join(', ') + ']；情绪方向 ' + (g.polarity ? g.polarity.transcript.label + ' / ' + g.polarity.candidate.label : '—') + '；问题类型 ' + (g.question_type ? g.question_type.transcript + ' / ' + g.question_type.candidate : '—') + '；主题冲突线索无。仍必须由人明确点“是”。';
  } else if (state.phase === 'confirm_pending') {
    box.className = 'callout warn';
    $('guardTitle').textContent = '你已人工选作候选（top3 或关键词建议）→ 仍需明确“是”确认，答案未解锁。';
    $('guardDetail').textContent = '原始守卫命中：' + (hits.join(', ') || '无') + '。这是人工候选选择' + (state.decision_code === 'manual_keyword_recall_selection' ? '（来自关键词召回的独立建议）' : '') + '，不是模型自动纠错，也不是验收；仍需再次明确确认。';
  } else if (state.phase === 'clarify') {
    box.className = 'callout warn';
    $('guardTitle').textContent = DECISION_TITLE[state.decision_code] || '先澄清 / 重说；不自动回答。';
    let detail = '守卫命中：' + (hits.join(', ') || state.decision_code) + '。阈值 cost ≤ ' + g.threshold_cost + '（非概率）';
    if (bestCost !== null) detail += '；top1 cost ' + bestCost.toFixed(3) + ' / 相似度 ' + (sim * 100).toFixed(1) + '%';
    detail += '。你可以重说/换样例，或从下方前三人工选一个问句（仍需确认）；不会自动给答案或播放。';
    if (state.decision_code === 'theme_conflict') detail += ' 主题冲突词：' + (g.theme_conflict_cues || []).join(', ') + '。';
    if (state.decision_code === 'negation_mismatch' && g.negation) detail += ' 转写否定线索存在性 [' + (g.negation.transcript_cues || []).join(', ') + '] ≠ 候选 [' + (g.negation.candidate_cues || []).join(', ') + ']。';
    if (state.decision_code === 'polarity_mismatch' && g.polarity) detail += ' 情绪方向：转写 ' + g.polarity.transcript.label + ' [' + (g.polarity.transcript.negative_cues || []).concat(g.polarity.transcript.positive_cues || []).join(', ') + '] vs 候选 ' + g.polarity.candidate.label + ' [' + (g.polarity.candidate.negative_cues || []).concat(g.polarity.candidate.positive_cues || []).join(', ') + ']。';
    if (state.decision_code === 'question_type_mismatch' && g.question_type) detail += ' 问题类型：转写 ' + g.question_type.transcript + ' vs 候选 ' + g.question_type.candidate + '。';
    $('guardDetail').textContent = detail;
  } else {
    box.hidden = true;
  }
}

function renderCandidates() {
  const ol = $('candidateList');
  ol.replaceChildren();
  if (!state.ranking) {
    const li = document.createElement('li');
    li.className = 'small';
    li.textContent = '尚未载入输入。';
    ol.appendChild(li);
    return;
  }
  const candidates = state.ranking.candidates || [];
  if (candidates.length === 0) {
    const li = document.createElement('li');
    li.className = 'small';
    li.textContent = '没有可用候选：归一化后为空。请重说、选择其他预录样例，或重置。';
    ol.appendChild(li);
    return;
  }
  const phaseAllowsSelect = state.phase === 'confirm_pending' || state.phase === 'clarify' || state.phase === 'rejected';
  candidates.forEach(function (c, i) {
    const li = document.createElement('li');
    li.className = 'candidate rank-' + (i + 1) + (state.proposed_qid === c.qid ? ' is-proposed' : '');
    li.dataset.candidateQid = c.qid;
    const rank = document.createElement('span');
    rank.className = 'candidate-rank';
    rank.textContent = String(i + 1);
    const body = document.createElement('div');
    body.className = 'candidate-body';
    const question = document.createElement('div');
    question.className = 'candidate-question';
    question.textContent = c.text;
    const metrics = document.createElement('div');
    metrics.className = 'candidate-metrics';
    metrics.textContent = c.qid + ' · ' + c.topic + ' · cost ' + c.cost.toFixed(3) + ' · 相似度 ' + (c.similarity * 100).toFixed(1) + '% · distance ' + c.distance + '/' + c.max_len;
    body.appendChild(question);
    body.appendChild(metrics);
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'btn candidate-select-btn';
    button.dataset.selectQid = c.qid;
    if (state.proposed_qid === c.qid) {
      button.textContent = '当前待确认';
      button.disabled = true;
    } else if (phaseAllowsSelect && !busy && !mic) {
      button.textContent = state.phase === 'confirm_pending' ? '改选此问句' : '选作候选（仍需确认）';
      button.addEventListener('click', function () { selectCandidate(c.qid, 'top3'); });
    } else {
      button.textContent = '本状态不可改选';
      button.disabled = true;
    }
    li.appendChild(rank);
    li.appendChild(body);
    li.appendChild(button);
    ol.appendChild(li);
  });
  if (state.ranking.tie_count > 1) {
    const li = document.createElement('li');
    li.className = 'small';
    li.textContent = '提示：并列最优候选 ' + state.ranking.tie_count + ' 个（同 cost）。';
    ol.appendChild(li);
  }
}

function renderConfirm() {
  const box = $('confirmBox');
  if (state.phase !== 'confirm_pending' || !state.proposed_qid) { box.hidden = true; return; }
  box.hidden = false;
  const q = questionFor(state.proposed_qid);
  const qtext = qidText(state.proposed_qid);
  $('confirmQuestion').textContent = qtext;
  let cand = state.ranking ? (state.ranking.candidates || []).find(function (c) { return c.qid === state.proposed_qid; }) : null;
  const manualKey = state.decision_code === 'manual_keyword_recall_selection';
  const manual = manualKey || state.decision_code === 'manual_candidate_selection' || state.decision_code === 'manual_top3_selection';
  $('confirmEyebrow').textContent = manualKey ? '待你确认 · 你从关键词召回建议人工改选（未解锁答案）' : (manual ? '待你确认 · 你从 top3 人工改选（未解锁答案）' : '待你确认 · ' + (state.matcher_mode === 'phonetic' ? '近音增强影子（Q/gate.py）原候选' : '原字符距离 top1 候选') + '（未解锁答案）');
  let meta = state.proposed_qid + ' · ' + (q && q.topic ? q.topic : '') + ' · 仍需明确确认';
  if (!cand && state.keyword_recall && state.keyword_recall.candidate && manualKey && state.keyword_recall.candidate.qid === state.proposed_qid) cand = state.keyword_recall.candidate;
  if (!cand && state.phonetic && state.phonetic.raw_qid === state.proposed_qid) { const rawCH = state.phonetic.raw_method === 'sound' ? state.phonetic.sound_channel : state.phonetic.char_channel; if (rawCH && rawCH.valid) cand = { cost: rawCH.cost, similarity: 1 - rawCH.cost }; }
  if (cand) meta += ' · cost ' + cand.cost.toFixed(3) + ' · 相似度 ' + (cand.similarity * 100).toFixed(1) + '%（非概率）';
  $('confirmMeta').textContent = meta;
}

function renderAnswer() {
  const box = $('answerBox');
  const ans = state.answer;
  const visible = !!ans && (state.phase === 'answer_ready' || state.phase === 'playing' || state.phase === 'completed');
  box.hidden = !visible;
  if (!visible) { $('answerText').textContent = ''; $('answerAid').textContent = '—'; $('answerMeta').textContent = ''; $('playStatus').textContent = ''; return; }
  $('answerAid').textContent = ans.answer_id;
  $('answerText').textContent = ans.text;
  $('answerMeta').textContent = '官方 61 条答复缓存之一 · ' + ans.wav_rel + ' · ' + ans.wav_bytes + ' bytes · ' + ans.duration_ms.toFixed(1) + ' ms · WAV SHA-256 ' + ans.wav_sha256.slice(0, 16) + '…';
  let status = playMessage;
  if (!status) {
    if (state.phase === 'answer_ready') status = state.last_error ? ('上次失败：' + state.last_error.code + '；已回到等待重试，不会自动重播。') : '尚未播放。点击只会取回本地 WAV、校验 SHA-256，并在通过后调用浏览器音频。';
    else if (state.phase === 'playing') status = '已发 play_requested，等待浏览器音频 ended。';
    else status = '播放结束：只表示浏览器音频 ended；不是板端或声学验收。';
  }
  $('playStatus').textContent = status;
}

function renderAcoustic() {
  const sample = currentSampleId ? sampleById[currentSampleId] : null;
  const ac = sample && sample.acoustic_display;
  if (!ac) {
    $('acousticCard').hidden = true;
    $('acousticEmpty').hidden = false;
    $('acousticEmpty').textContent = '当前非预录样例：没有原声学候选。本页不运行原声学模型；原声学只对 12 个预录样例有 033 历史 top1 可并排看。';
    return;
  }
  $('acousticCard').hidden = false;
  $('acousticEmpty').hidden = true;
  $('acousticQuestion').textContent = ac.question_text;
  $('acousticMeta').textContent = '033 F5000 gpu_replay top1：' + ac.qid + ' · ' + ac.topic + ' · intent ' + ac.intent + ' · 历史回放，仅显示，不参与路由/不是本轮推理。';
}

function sourceDescription() {
  if (!state.transcript_source) return '尚未载入输入';
  const source = state.transcript_source;
  if (source === 'precomputed_blind_transcript_033') {
    const s = currentSampleId ? sampleById[currentSampleId] : null;
    return SOURCE_ZH[source] + (s ? ' · ' + s.sample_id + ' · 033 原记录 elapsed ' + s.transcript_elapsed_s_033 + ' s / audio ' + s.transcript_asr_duration_s_033 + ' s / avg_logprob ' + s.transcript_avg_logprob_033 : '');
  }
  if (source === 'synthetic_text_test') return SOURCE_ZH[source];
  if (lastBackend && lastBackend.input) {
    return SOURCE_ZH[source] + ' · input sha256 ' + String(lastBackend.input.sha256 || '').slice(0, 16) + '… · language ' + (lastBackend.language || '?');
  }
  return SOURCE_ZH[source] || source;
}

function renderTimingAndMeta() {
  const src = state.transcript_source;
  const rt = state.timings ? state.timings.retrieval_ms : null;
  $('timingRetrieval').textContent = rt === null || rt === undefined ? '—' : rt.toFixed(2) + ' ms';
  let asrText = '—';
  let note = '尚未转写。预生成文本不把历史耗时报成这次实测。';
  if (src === 'precomputed_blind_transcript_033') {
    const s = currentSampleId ? sampleById[currentSampleId] : null;
    asrText = s ? ('未新测 · 033 原记录 ' + Math.round(s.transcript_elapsed_s_033 * 1000) + ' ms') : '未新测（033 预生成文本）';
    note = 'ASR 栏是 033 原记录，只用于背景，不是这次实测。检索栏是当前浏览器单次 analyzeTranscript 的 performance.now 值（非隔离、非性能验收）。';
  } else if (src === 'synthetic_text_test') {
    asrText = '不适用（合成文本，无 ASR）';
    note = '合成文本没有音频也没有 ASR 耗时。检索栏只是当前浏览器规则层的单次实测，不是模型准确率。';
  } else if (src === 'local_whisper_replay' || src === 'live_microphone') {
    const t = state.timings && state.timings.asr_ms !== null && state.timings.asr_ms !== undefined ? state.timings.asr_ms.toFixed(1) + ' ms（transcribe）' : '未记录';
    asrText = t;
    if (lastBackend && lastBackend.timing_ms) {
      const bm = lastBackend.timing_ms;
      note = '本机 Whisper CPU int8 单次请求：transcribe ' + Number(bm.transcribe).toFixed(1) + ' ms；total ' + Number(bm.total).toFixed(1) + ' ms；本次模型加载 ' + Number(bm.load_this_request || 0).toFixed(1) + ' ms。负载未隔离，不能当板端或性能验收。';
    } else note = '本机 Whisper 单次请求；非隔离，不能当板端或性能验收。';
  }
  if (busy && busyMessage) note = busyMessage;
  $('timingAsr').textContent = asrText;
  $('timingNote').textContent = note;
  $('transcriptSourceMeta').textContent = sourceDescription();
}

function renderSession() {
  $('sessionMeta').textContent = sessionId + ' · seq ' + state.seq + ' · ' + events.length + ' 条状态事件（仅内存，不是验收记录）';
  const strip = $('countsStrip');
  strip.replaceChildren();
  COUNT_LABELS.forEach(function (pair) {
    const span = document.createElement('span');
    span.className = 'count-chip';
    span.textContent = pair[1];
    const b = document.createElement('b');
    b.textContent = String(state.counts[pair[0]] || 0);
    span.appendChild(b);
    strip.appendChild(span);
  });
  const ol = $('logList');
  ol.replaceChildren();
  events.forEach(function (ev, i) {
    const li = document.createElement('li');
    if (i === events.length - 1) li.className = 'current';
    let line = i + ' · ' + ev.action.type;
    if (ev.from_phase || ev.to_phase) line += ' · ' + (ev.from_phase || 'idle') + ' → ' + ev.to_phase;
    if (ev.effect && ev.effect.type) line += ' ⇒ ' + ev.effect.type;
    li.textContent = line;
    ol.appendChild(li);
  });
  ol.scrollTop = ol.scrollHeight;
}

function renderEvidence() {
  if ($('evidenceText').textContent) return;
  const p = B.provenance;
  const w = B.whisper_model;
  const pp = B.phonetic_gate_policy || {};
  const lines = [
    'status=' + B.status + ' | signable=' + B.signable + ' | acceptance_claimed=' + B.acceptance_claimed,
    'LOCK_MANIFEST sha256 ' + p.lock_manifest_sha256,
    'official CSV sha256 ' + p.official_csv_sha256,
    'D/033 textprobe.py source sha256 ' + p.textprobe_py_source_sha256,
    'Q gate.py sha256 ' + p.gate_py_sha256 + ' | Q phonetic_whisper.csv sha256 ' + p.phonetic_whisper_sha256,
    'Q paired.csv sha256 ' + p.paired_csv_sha256 + ' | Q replay20.csv sha256 ' + p.replay20_csv_sha256,
    'keyword rules 035 sha256 ' + p.keyword_rules_sha256 + ' | design sha256 ' + p.design_sha256,
    'Whisper model.bin bytes ' + w.model_bin_bytes + ' sha256 ' + w.model_bin_sha256,
    'Whisper config sha256 ' + w.config_sha256 + ' | tokenizer ' + w.tokenizer_sha256 + ' | vocabulary ' + w.vocabulary_sha256,
    'Whisper preprocessing: ' + (w.preprocessing || 'locked 034 preprocessing'),
    'Matcher 035: original char top3 plus frozen Q/gate.py shadow; threshold max_normalized_edit_cost=' + B.thresholds.max_normalized_edit_cost + ' (non-probability) | guard order ' + B.guard_order.join(', '),
    'Q/gate shadow records: ' + (pp.runtime_records_normalized || Object.keys(B.phonetic_records || {}).length) + ' unique normalized; threshold=' + (pp.threshold_cost === undefined ? B.thresholds.max_normalized_edit_cost : pp.threshold_cost) + '; ties==1; raw char first then sound fallback; both valid and answering differently => abstain.',
    'Keyword recall: advisory only, 40 frozen rules covering the 40 intents in the 41 paraphrase inputs; never sets proposed_qid automatically and never bypasses confirmation.',
    'Thresholds are edit-cost gates, not probability or calibrated accuracy; 4-speaker regression not used to tune. No direct answer, no automatic audio, no upload.',
    'Mic limit ' + B.thresholds.max_mic_record_ms + ' ms; accepted local WAV <= ' + B.thresholds.max_local_wav_bytes + ' bytes, 16 kHz mono PCM16',
    '033 acoustic display: only a historical F5000 top1 for a prerecorded sample; not new inference and not used for routing.',
    'This PC page: no training, no tuning, no training data writeback, no formal version switch, no cloud upload, no board or serial I/O. 034 page/port is not touched.'
  ];
  $('evidenceText').textContent = lines.join(String.fromCharCode(10));
}

function render() {
  renderControls();
  renderMode();
  renderPhonetic();
  $('phaseBadge').textContent = state.phase;
  $('phaseBadge').dataset.phase = state.phase;
  $('rawTranscript').textContent = state.transcript === null ? '—' : (state.transcript === '' ? '（空字符串）' : state.transcript);
  $('normalizedText').textContent = state.normalized_transcript === null ? '—' : (state.normalized_transcript === '' ? '（空）' : state.normalized_transcript);
  renderGuard();
  renderCandidates();
  renderRecall();
  renderConfirm();
  $('rejectedBox').hidden = state.phase !== 'rejected';
  renderAnswer();
  renderAcoustic();
  renderTimingAndMeta();
  renderSession();
  const errBox = $('uiError');
  if (uiErrorMsg) { errBox.hidden = false; errBox.textContent = uiErrorMsg; } else { errBox.hidden = true; errBox.textContent = ''; }
  renderEvidence();
}

function populateOptions() {
  const sampleSelect = $('sampleSelect');
  B.samples.forEach(function (s) {
    const opt = document.createElement('option');
    opt.value = s.sample_id;
    opt.textContent = s.sample_id + ' · ' + s.display_label + ' · ' + (s.duration_ms / 1000).toFixed(2) + ' s · ' + (s.acoustic_display ? ('原声学 top1 ' + s.acoustic_display.qid) : '无原声学对照');
    sampleSelect.appendChild(opt);
  });
  const syntheticSelect = $('syntheticSelect');
  SYNTHETIC_PRESETS.forEach(function (p) {
    const opt = document.createElement('option');
    opt.value = p.id;
    opt.textContent = p.label;
    syntheticSelect.appendChild(opt);
  });
}

function wireEvents() {
  $('loadSampleBtn').addEventListener('click', function () { loadPrecomputedSample(false); });
  $('sampleWhisperBtn').addEventListener('click', function () { localWhisperSelected(); });
  $('runSyntheticBtn').addEventListener('click', runSynthetic);
  $('modeCharBtn').addEventListener('click', function () { setMatcherMode('char'); });
  $('modePhoneticBtn').addEventListener('click', function () { setMatcherMode('phonetic'); });
  $('recallSelectBtn').addEventListener('click', function () { if (state.keyword_recall && state.keyword_recall.candidate) selectCandidate(state.keyword_recall.candidate.qid, 'recall'); });
  $('confirmYesBtn').addEventListener('click', confirmYes);
  $('confirmNoBtn').addEventListener('click', confirmNo);
  $('resetInputBtn').addEventListener('click', resetInput);
  $('playBtn').addEventListener('click', function () { manualPlay(); });
  $('startMicBtn').addEventListener('click', function () { startMic(); });
  $('stopMicBtn').addEventListener('click', function () { if (mic) finishMic(mic, false); });
  $('downloadBtn').addEventListener('click', function () {
    const text = buildJsonl();
    const blob = new Blob([text], { type: 'application/x-ndjson;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = '035_HD_demo_' + sessionId + '.jsonl';
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 1500);
  });
  window.addEventListener('pagehide', function () {
    cleanupAudio();
    if (mic) {
      try { mic.processor.onaudioprocess = null; mic.source.disconnect(); mic.processor.disconnect(); mic.gain.disconnect(); mic.stream.getTracks().forEach(function (t) { t.stop(); }); mic.ctx.close(); } catch (err) { /* ignore */ }
      mic = null;
    }
  });
}

function buildJsonl() {
  return events.map(function (ev) { return JSON.stringify(ev); }).join(String.fromCharCode(10)) + (events.length ? String.fromCharCode(10) : '');
}

function debugSnapshot() {
  return {
    state: deepClone(state), events: deepClone(events), currentSampleId: currentSampleId,
    busy: busy, micActive: !!mic, audioActive: !!audio, uiError: uiErrorMsg,
    playMessage: playMessage, micMessage: micMessage, busyMessage: busyMessage
  };
}

window.AITOY035_APP = {
  debug: {
    getState: function () { return deepClone(state); },
    getEvents: function () { return deepClone(events); },
    buildJsonl: buildJsonl,
    getCurrentSampleId: function () { return currentSampleId; },
    getUi: debugSnapshot,
    version: 'aitoy.035.harness_d.pc_app.v1'
  }
};

populateOptions();
wireEvents();
state = core.initialState(B, { session_id: sessionId });
events = [];
addInitEvent();
$('sampleSelect').value = B.samples[0].sample_id;
loadPrecomputedSample(true);
})();
