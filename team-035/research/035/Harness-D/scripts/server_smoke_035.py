#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""035 Harness-D: loopback server + local Whisper + malformed input smoke.
Starts only this batch's server in a child process with random loopback port.
No real microphone, no board, no upload, no persistent raw audio.
"""
from __future__ import annotations
import datetime as dt
import hashlib, http.client, io, json, os, pathlib, struct, subprocess, sys, threading, time, wave

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / 'out'
SERVER = ROOT / 'scripts' / 'server_035.py'
BUNDLE = json.loads((ROOT / 'data' / 'review_bundle_035.json').read_text(encoding='utf-8'))
REPORT = {'schema': 'aitoy.035.harness_d.server_smoke.v1', 'status': 'running',
          'started_local': dt.datetime.now().astimezone().isoformat(), 'bound_to': '127.0.0.1 only',
          'real_human_data': False, 'simulated_microphone': False, 'board_or_cloud_used': False,
          'checks': []}

def check(name, ok, detail=None):
    REPORT['checks'].append({'name': name, 'pass': bool(ok), 'detail': detail})
    if not ok: print('FAIL ' + name + ': ' + str(detail)[:800], flush=True)

def wav_bytes(rate=16000, channels=1, width=2, frames=0):
    bio = io.BytesIO()
    with wave.open(bio, 'wb') as w:
        w.setnchannels(channels); w.setsampwidth(width); w.setframerate(rate)
        if frames: w.writeframes(b'\x00\x00' * frames)
    return bio.getvalue()

proc = None
stderr_text = ''
try:
    t0 = time.perf_counter()
    proc = subprocess.Popen([sys.executable, '-B', '-X', 'utf8', str(SERVER), '--host', '127.0.0.1', '--port', '0', '--no-open'],
                            cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8', errors='replace', bufsize=1)
    ready = []
    def pump_stdout():
        for line in proc.stdout:
            if line.startswith('AITOY035_READY '):
                try: ready.append(json.loads(line[len('AITOY035_READY '):]))
                except Exception as e: REPORT['ready_parse_error'] = str(e)
    th = threading.Thread(target=pump_stdout, daemon=True); th.start()
    deadline = time.monotonic() + 45
    while not ready and proc.poll() is None and time.monotonic() < deadline: time.sleep(0.05)
    if not ready:
        raise RuntimeError('server did not announce READY; exit=' + str(proc.poll()))
    info = ready[0]; port = int(info['port']); host = '127.0.0.1'
    REPORT['server'] = {'pid': proc.pid, 'port': port, 'url_announced': info['url'], 'ready_after_s': round(time.perf_counter() - t0, 3)}
    check('server announces loopback-only host', info['host'] == host and info['url'].startswith('http://127.0.0.1:'))
    check('server is listening on an ephemeral nonzero port', port > 0 and proc.poll() is None)

    def req(method, path, body=None, headers=None, timeout=240):
        conn = http.client.HTTPConnection(host, port, timeout=timeout)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            resp = conn.getresponse(); data = resp.read(); hs = dict((k.lower(), v) for k, v in resp.getheaders())
            return resp.status, hs, data
        finally:
            conn.close()

    def jreq(method, path, body=None, headers=None, timeout=240):
        st, hs, data = req(method, path, body, headers, timeout)
        try: return st, hs, json.loads(data.decode('utf-8'))
        except Exception: return st, hs, {'_raw_prefix': data[:200].decode('utf-8', 'replace')}

    st, hs, health0 = jreq('GET', '/api/health')
    REPORT['health_before_whisper'] = health0
    check('GET /api/health is 200 and schema ok', st == 200 and health0.get('status') == 'ok' and health0.get('schema') == 'aitoy.035.harness_d.local_server.v1')
    check('service declares PC-strong-model demo scope with no uploads', 'PC_strong_model_demo' in health0.get('service_scope', '') and health0.get('uploads_saved') is False)
    check('health before replay reports lazy model not yet loaded', health0.get('model_loaded') is False and health0.get('load_count') == 0)
    check('health model metadata has locked model.bin SHA and 4 threads requested', health0.get('model', {}).get('model_files_sha256', {}).get('model.bin') == BUNDLE['whisper_model']['model_bin_sha256'] and health0['model'].get('cpu_threads_requested') == 4)

    st, hs, idx = req('GET', '/')
    html = idx.decode('utf-8', 'replace')
    REPORT['static'] = {'index_status': st, 'index_header_keys': sorted(hs.keys()), 'index_bytes': len(idx),
                        'content_security_policy': hs.get('content-security-policy'), 'cache_control': hs.get('cache-control')}
    check('GET / returns local index with strict CSP and no-store', st == 200 and 'id="rawTranscript"' in html and "default-src 'self'" in hs.get('content-security-policy', '') and hs.get('cache-control') == 'no-store')
    check('served index has no remote script or stylesheet dependency', ('http://' not in html) and ('https://' not in html))
    st, hs, nope = jreq('GET', '/api/not-a-real-endpoint')
    check('unknown GET API gives 404 unknown_api', st == 404 and nope.get('error', {}).get('code') == 'unknown_api')

    # --- malformed requests before model load; none may reach transcription ---
    neg = []
    def bad(name, body, headers, want_status, want_code):
        st, hs, obj = jreq('POST', '/api/transcribe', body, headers)
        ok = st == want_status and obj.get('ok') is False and obj.get('error', {}).get('code') == want_code
        neg.append({'name': name, 'status': st, 'code': obj.get('error', {}).get('code'), 'pass': bool(ok)})
        check('reject ' + name + ' (' + str(want_status) + ' ' + want_code + ')', ok, obj)
        return st, hs, obj

    bad('bad content type', b'not a wav', {'Content-Type': 'text/plain'}, 415, 'bad_content_type')
    bad('empty body', b'', {'Content-Type': 'audio/wav'}, 422, 'empty_audio_body')
    bad('non RIFF bytes', b'not a wave file at all', {'Content-Type': 'audio/wav'}, 422, 'invalid_wav_riff')
    bad('bad WAV header', b'RIFF' + struct.pack('<I', 10) + b'WAVE', {'Content-Type': 'audio/wav'}, 422, 'invalid_wav_header')
    bad('wrong sample rate 24 kHz', wav_bytes(24000, 1, 2, 480), {'Content-Type': 'audio/wav'}, 422, 'wav_must_be_mono_s16le_16000hz')
    bad('stereo instead of mono', wav_bytes(16000, 2, 2, 160), {'Content-Type': 'audio/wav'}, 422, 'wav_must_be_mono_s16le_16000hz')
    bad('zero frames', wav_bytes(16000, 1, 2, 0), {'Content-Type': 'audio/wav'}, 422, 'wav_has_no_frames')
    bad('WAV over 10 seconds', wav_bytes(16000, 1, 2, 160001), {'Content-Type': 'audio/wav'}, 422, 'wav_too_long_over_10s')
    # Header says 16000 frames but the file has only 10 PCM bytes: must fail, never transcribe a truncated clip.
    wb = wav_bytes(16000, 1, 2, 16000)
    bad('short read / truncated PCM', wb[:44 + 10], {'Content-Type': 'audio/wav'}, 422, 'wav_short_read')
    bad('body over 2,000,000 byte guard', b'RIFF' + b'0' * 1999997, {'Content-Type': 'audio/wav'}, 413, 'payload_too_large')
    REPORT['negative_cases'] = neg
    st, hs, health_neg = jreq('GET', '/api/health')
    REPORT['health_after_negative_only'] = health_neg
    check('malformed requests did not load the model', health_neg.get('model_loaded') is False and health_neg.get('load_count') == 0)
    check('all ten malformed-input cases rejected with the expected structured error', len(neg) == 10 and all(n['pass'] for n in neg))

    # --- actual local Whisper replay of all 12 locked samples, one at a time (not a benchmark) ---
    replay = []
    for s in BUNDLE['samples']:
        wavp = ROOT / 'web' / s['wav_rel']
        wavraw = wavp.read_bytes(); wavsha = hashlib.sha256(wavraw).hexdigest()
        before_health = health_neg
        t_send = time.perf_counter()
        st, hs, obj = jreq('POST', '/api/transcribe', wavraw, {'Content-Type': 'audio/wav'}, timeout=300)
        wall = round((time.perf_counter() - t_send) * 1000, 3)
        row = {'sample_id': s['sample_id'], 'http_status': st, 'ok': obj.get('ok') is True,
               'http_wall_ms_client_incl_network_single_request': wall,
               'wav_sha256': wavsha, 'wav_bytes': len(wavraw),
               'transcript': obj.get('transcript'), 'precomputed_transcript': s['transcript_precomputed'],
               'transcript_equals_precomputed_033': obj.get('transcript') == s['transcript_precomputed'],
               'timing_ms_server': obj.get('timing_ms'), 'avg_logprob': obj.get('avg_logprob'), 'no_speech_prob': obj.get('no_speech_prob'),
               'input': obj.get('input'), 'language': obj.get('language'), 'asr_duration_s': obj.get('asr_duration')}
        replay.append(row); REPORT['whisper_replays'] = replay
        print('replay ' + s['sample_id'] + ' status=' + str(st) + ' wall=' + str(wall) + ' text=' + repr(obj.get('transcript')), flush=True)
        if st != 200 or obj.get('ok') is not True:
            check('local Whisper replay ' + s['sample_id'] + ' returns 200/ok', False, obj); continue
        check('local Whisper replay ' + s['sample_id'] + ' returns 200/ok and identical input SHA',
              obj.get('input', {}).get('sha256') == wavsha and obj.get('input', {}).get('bytes') == len(wavraw))
        check('local Whisper replay ' + s['sample_id'] + ' preserves source PCM metadata',
              obj.get('input', {}).get('sample_rate') == 16000 and obj.get('input', {}).get('frames') == s['frames'] and obj['input'].get('channels') == 1)
        check('local Whisper replay ' + s['sample_id'] + ' yields a nonempty transcript and finite timing',
              isinstance(obj.get('transcript'), str) and len(obj['transcript'].strip()) > 0 and all(isinstance(obj.get('timing_ms', {}).get(k), (int, float)) and obj['timing_ms'][k] >= 0 for k in ('total', 'transcribe', 'load_this_request')))

    st, hs, health1 = jreq('GET', '/api/health')
    REPORT['health_after_replay'] = health1
    check('health after replay reports model loaded exactly once', health1.get('model_loaded') is True and health1.get('load_count') == 1)
    check('model load and finite positive transcribe timings are recorded on at least first replay', bool(replay) and replay[0].get('timing_ms_server', {}).get('load_this_request', 0) > 0 and all((r.get('timing_ms_server') or {}).get('transcribe', 0) > 0 for r in replay))
    REPORT['replay_transcript_matches_precomputed'] = sum(1 for r in replay if r['transcript_equals_precomputed_033'])
    REPORT['replay_count'] = len(replay)
    REPORT['timing_scope_note'] = 'Single local unisolated CPU runs, concurrent with other local work; not a performance acceptance or board-latency measurement.'
    REPORT['mean_client_wall_ms_incl_local_http'] = round(sum(r['http_wall_ms_client_incl_network_single_request'] for r in replay) / max(1, len(replay)), 3)
    REPORT['mean_server_transcribe_ms'] = round(sum((r.get('timing_ms_server') or {}).get('transcribe', 0) for r in replay) / max(1, len(replay)), 3)
    REPORT['status'] = 'pass' if all(c['pass'] for c in REPORT['checks']) else 'fail'
except Exception as e:
    import traceback
    REPORT['status'] = 'fail'; REPORT['error'] = type(e).__name__ + ': ' + str(e); REPORT['traceback'] = traceback.format_exc()
finally:
    if proc is not None:
        try:
            proc.terminate()
            try: proc.wait(timeout=8)
            except Exception: proc.kill(); proc.wait(timeout=5)
        except Exception as e: REPORT['terminate_error'] = str(e)
        try:
            if proc.stderr is not None: stderr_text = proc.stderr.read()
        except Exception: pass
        REPORT['server_exit_code'] = proc.returncode
    REPORT['server_stderr_line_count'] = len(stderr_text.splitlines())
    REPORT['server_stderr_tail'] = stderr_text.splitlines()[-8:]
    REPORT['finished_local'] = dt.datetime.now().astimezone().isoformat()
    REPORT['checks_total'] = len(REPORT['checks']); REPORT['checks_passed'] = sum(1 for c in REPORT['checks'] if c['pass']); REPORT['checks_failed'] = REPORT['checks_total'] - REPORT['checks_passed']
OUT.mkdir(exist_ok=True)
(OUT / 'SERVER_SMOKE_035.json').write_text(json.dumps(REPORT, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(json.dumps({'status': REPORT['status'], 'checks_total': REPORT.get('checks_total'), 'checks_passed': REPORT.get('checks_passed'), 'checks_failed': REPORT.get('checks_failed'), 'replay_count': REPORT.get('replay_count'), 'replay_transcript_matches_precomputed': REPORT.get('replay_transcript_matches_precomputed')}, ensure_ascii=False))
sys.exit(0 if REPORT['status'] == 'pass' else 1)
