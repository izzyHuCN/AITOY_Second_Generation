#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""035 Harness-D: local-only PC strong-model demo server.
Binds loopback only. Serves static web/ and one POST /api/transcribe using existing local faster-whisper.
No uploads, no saved request audio, no mic access from server, no truth labels, no answer routing here.
"""
from __future__ import annotations
import argparse, hashlib, io, json, os, sys, threading, time, wave, webbrowser
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
SPECIAL = ROOT.parents[3]
ALIGN = SPECIAL / 'voice-diversity' / 'align-local'
MODEL_DIR = ALIGN / 'model'
DEPS = ALIGN / 'deps'
MAX_BYTES = 2_000_000
MAX_MS = 10_000
SERVICE = 'aitoy.035.harness_d.local_server.v1'
MODEL_FILES = ['model.bin', 'config.json', 'tokenizer.json', 'vocabulary.txt']
os.environ.setdefault('HF_HUB_OFFLINE', '1')
os.environ.setdefault('TRANSFORMERS_OFFLINE', '1')
os.environ.setdefault('TOKENIZERS_PARALLELISM', 'false')

def sha_bytes(data): return hashlib.sha256(data).hexdigest()
def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()

MODEL_META_BASE = {
    'model_label': 'local faster-whisper English-only base.en-scale CPU int8; PC strong-model reference only',
    'device': 'cpu', 'compute_type': 'int8', 'cpu_threads_requested': 4,
    'runtime': {'faster_whisper': None, 'ctranslate2': None, 'numpy': None},
    'decoding': {'language': 'en', 'beam_size': 5, 'best_of': 5, 'patience': 1.0,
                 'condition_on_previous_text': False, 'temperature': 0.0,
                 'word_timestamps': False, 'vad_filter': False, 'without_timestamps': False},
    'model_files_sha256': {}, 'model_files_bytes': {}
}
for _name in MODEL_FILES:
    _p = MODEL_DIR / _name
    MODEL_META_BASE['model_files_sha256'][_name] = sha_file(_p)
    MODEL_META_BASE['model_files_bytes'][_name] = _p.stat().st_size

MODEL = None
MODEL_LOCK = threading.Lock()
LOAD_MS = None
LOAD_COUNT = 0

def load_model(threads=4):
    global MODEL, LOAD_MS, LOAD_COUNT
    if MODEL is not None: return MODEL
    if str(DEPS) not in sys.path: sys.path.insert(0, str(DEPS))
    import faster_whisper, ctranslate2, numpy
    from faster_whisper import WhisperModel
    MODEL_META_BASE['runtime'] = {'faster_whisper': faster_whisper.__version__, 'ctranslate2': ctranslate2.__version__, 'numpy': numpy.__version__}
    t0 = time.perf_counter()
    MODEL = WhisperModel(str(MODEL_DIR), device='cpu', compute_type='int8', cpu_threads=threads, local_files_only=True)
    LOAD_MS = round((time.perf_counter() - t0) * 1000, 3)
    LOAD_COUNT += 1
    return MODEL

def read_and_validate_wav(body):
    if len(body) == 0: raise ValueError('empty_audio_body')
    if len(body) > MAX_BYTES: raise ValueError('payload_too_large')
    if body[:4] != b'RIFF' or body[8:12] != b'WAVE': raise ValueError('invalid_wav_riff')
    try:
        w = wave.open(io.BytesIO(body), 'rb')
    except Exception as e: raise ValueError('invalid_wav_header')
    with w:
        ch, sw, sr, nf = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        if (ch, sw, sr) != (1, 2, 16000): raise ValueError('wav_must_be_mono_s16le_16000hz')
        if nf <= 0: raise ValueError('wav_has_no_frames')
        dur_ms = round(nf / sr * 1000, 3)
        if dur_ms > MAX_MS: raise ValueError('wav_too_long_over_10s')
        pcm = w.readframes(nf)
    if len(pcm) != nf * 2: raise ValueError('wav_short_read')
    return pcm, {'frames': nf, 'duration_ms': dur_ms, 'sample_rate': sr, 'channels': ch, 'sample_width_bytes': sw, 'bytes': len(body)}

def transcribe_pcm(pcm):
    global MODEL
    t0 = time.perf_counter()
    with MODEL_LOCK:
        # load_model inserts locked ALIGN/deps before numpy is first imported
        model = load_model(4)
        import numpy as np
        t1 = time.perf_counter()
        audio = np.frombuffer(pcm, dtype='<i2').astype(np.float32) / 32768.0
        seg_iter, info = model.transcribe(audio, language='en', beam_size=5, best_of=5, patience=1.0,
            condition_on_previous_text=False, temperature=0.0, word_timestamps=False, vad_filter=False, without_timestamps=False)
        segs = list(seg_iter)
        t2 = time.perf_counter()
    text = ' '.join(s.text.strip() for s in segs).strip()
    seg_out = [{'text': s.text.strip(), 'avg_logprob': round(float(s.avg_logprob), 6),
                'no_speech_prob': round(float(s.no_speech_prob), 6), 'compression_ratio': round(float(s.compression_ratio), 6),
                'start': round(float(s.start), 3), 'end': round(float(s.end), 3)} for s in segs]
    avg = round(float(np.mean([s.avg_logprob for s in segs])), 6) if segs else None
    ns = round(float(np.mean([s.no_speech_prob for s in segs])), 6) if segs else None
    return {'schema': 'aitoy.035.harness_d.transcribe_response.v1', 'ok': True, 'transcript': text,
            'segments': seg_out, 'avg_logprob': avg, 'no_speech_prob': ns,
            'asr_duration': round(float(info.duration), 3) if info.duration is not None else None,
            'language': getattr(info, 'language', 'en'), 'language_probability': round(float(getattr(info, 'language_probability', 0.0) or 0.0), 6),
            'timing_ms': {'total': round((t2 - t0) * 1000, 3), 'load_this_request': round((t1 - t0) * 1000, 3) if LOAD_COUNT and LOAD_MS is not None else 0.0,
                          'transcribe': round((t2 - t1) * 1000, 3)},
            'timing_note': 'single unisolated local CPU run; not a performance acceptance measurement',
            'model': MODEL_META_BASE}

def state_snapshot():
    return {'schema': SERVICE, 'status': 'ok', 'pid': os.getpid(), 'instance_token': os.environ.get('AITOY035_INSTANCE_TOKEN'), 'model_loaded': MODEL is not None, 'load_count': LOAD_COUNT, 'load_ms': LOAD_MS,
            'service_scope': 'loopback_only_PC_strong_model_demo_not_board_acceptance', 'max_wav_bytes': MAX_BYTES, 'max_duration_ms': MAX_MS,
            'model': MODEL_META_BASE, 'uploads_saved': False}

class Handler(SimpleHTTPRequestHandler):
    server_version = 'Aitoy035LocalOnly/1.0'
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT / 'web'), **kw)
    def log_message(self, fmt, *args):
        # Log only a short method/path/status; never body or transcript.
        try: line = fmt % args
        except Exception: line = fmt
        sys.stderr.write('[035-http] ' + line.split('\n')[0] + '\n')
    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; media-src 'self' blob:; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'self'; form-action 'none'; frame-ancestors 'none'")
        super().end_headers()
    def send_json(self, code, obj):
        raw = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code); self.send_header('Content-Type', 'application/json; charset=utf-8'); self.send_header('Content-Length', str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def do_GET(self):
        p = urlparse(self.path).path
        if p == '/api/health':
            self.send_json(200, state_snapshot()); return
        if p.startswith('/api/'):
            self.send_json(404, {'ok': False, 'error': {'code': 'unknown_api', 'message': 'Unknown local API path'}}); return
        if p == '/': self.path = '/index.html'
        super().do_GET()
    def do_POST(self):
        p = urlparse(self.path).path
        if p != '/api/transcribe':
            self.send_json(404, {'ok': False, 'error': {'code': 'unknown_api', 'message': 'Only /api/transcribe is supported'}}); return
        ctype = (self.headers.get('Content-Type') or '').split(';')[0].strip().lower()
        if ctype not in ('audio/wav', 'audio/x-wav', 'application/octet-stream'):
            self.send_json(415, {'ok': False, 'error': {'code': 'bad_content_type', 'message': 'Content-Type must be audio/wav'}}); return
        try: n = int(self.headers.get('Content-Length') or '-1')
        except Exception: n = -1
        if n <= 0: self.send_json(422, {'ok': False, 'error': {'code': 'empty_audio_body', 'message': 'A nonempty WAV body is required'}}); return
        if n > MAX_BYTES:
            # Drain a bounded oversize body without storing or transcribing it, so the local browser can read the JSON 413.
            # Larger advertised bodies close the connection instead of allocating unbounded memory.
            if n <= 8_000_000:
                left = n
                while left > 0:
                    chunk = self.rfile.read(min(65536, left))
                    if not chunk: break
                    left -= len(chunk)
            else:
                self.close_connection = True
            self.send_json(413, {'ok': False, 'error': {'code': 'payload_too_large', 'message': 'WAV exceeds 2,000,000 byte demo guard'}}); return
        body = self.rfile.read(n)
        try:
            pcm, meta = read_and_validate_wav(body)
        except ValueError as e:
            self.send_json(422, {'ok': False, 'error': {'code': str(e), 'message': 'WAV rejected: ' + str(e)}}); return
        try:
            res = transcribe_pcm(pcm)
        except Exception as e:
            # Do not leak full environment; report a bounded exception type/message for local diagnosis.
            self.send_json(503, {'ok': False, 'error': {'code': 'local_whisper_error', 'message': (type(e).__name__ + ': ' + str(e))[:500]}}); return
        res['input'] = {'sha256': sha_bytes(body), 'bytes': len(body), **meta}
        self.send_json(200, res)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--host', default='127.0.0.1'); ap.add_argument('--port', type=int, default=0)
    ap.add_argument('--open', action='store_true'); ap.add_argument('--no-open', action='store_true')
    args = ap.parse_args()
    if args.host not in ('127.0.0.1', 'localhost'): raise SystemExit('Refusing non-loopback host: this is a local-only demo')
    srv = ThreadingHTTPServer((args.host, args.port), Handler); srv.daemon_threads = True
    port = srv.server_address[1]; url = 'http://127.0.0.1:%d/' % port
    print('AITOY035_READY ' + json.dumps({'url': url, 'port': port, 'host': '127.0.0.1', 'pid': os.getpid()}, ensure_ascii=False), flush=True)
    if args.open and not args.no_open:
        try: webbrowser.open(url)
        except Exception as e: print('browser_open_failed: ' + str(e), file=sys.stderr, flush=True)
    try: srv.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt: pass
    finally: srv.server_close()

if __name__ == '__main__': main()
