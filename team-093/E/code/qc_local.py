# -*- coding: utf-8 -*-
import sys, os, io, json, hashlib, math, collections, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C
import numpy as np
import soundfile as sf
import rules92 as R

D0 = C.D0
AUDIO_092 = os.path.join(D0, '092', 'short', 'audio')
AUDIO_085 = os.path.join(D0, '085', 'train', 'audio')

_t = np.arange(-36, 37)
_fir = np.stack([.64 * np.sinc(.64 * (_t - z)) * np.kaiser(73, 9) for z in [0, .5]])
_fir = _fir / _fir.sum(1, keepdims=True)

def pcm_libritts(b):
    import wave
    with wave.open(io.BytesIO(b)) as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 24000)
        a = np.frombuffer(w.readframes(w.getnframes()), '<i2')
        assert len(a) == w.getnframes()
    x = np.lib.stride_tricks.sliding_window_view(np.pad(a.astype(float), (36, 38)), 73)
    y = np.stack([np.einsum('ij,j->i', x[h::3][:((len(a) + 2) // 3)], _fir[h]) for h in (0, 1)], 1).ravel()
    return np.rint(y[:(2 * len(a) + 1) // 3]).clip(-32768, 32767).astype('<i2')

def pcm_vctk(b):
    x, hz = sf.read(io.BytesIO(b), dtype='int16')
    assert hz == 48000 and x.ndim == 1, (hz, x.shape)
    assert hashlib.md5(x.tobytes()).digest() == b[26:42]
    tt = np.arange(-60, 61)
    h = .30 * np.sinc(tt * .30) * np.kaiser(121, 9)
    return np.rint(np.convolve(x, h / h.sum(), 'same')[::3]).clip(-32768, 32767).astype('<i2')

def pcm_mp3(b):
    y, rate = sf.read(io.BytesIO(b), dtype='float64')
    assert y.ndim == 1 and np.isfinite(y).all(), (rate, y.shape)
    if rate % 16000:
        g = math.gcd(rate, 16000); up = 16000 // g; down = rate // g
        assert up <= 320 and rate >= 16000
        radius = math.ceil(20 * down / up)
        z = np.empty(round(len(y) * up / down))
        windows = np.lib.stride_tricks.sliding_window_view(np.pad(y, (radius, radius + 2)), 2 * radius + 1)
        for h in range(up):
            off, frac = divmod(h * down, up)
            taps = np.sinc((np.arange(-radius, radius + 1) - frac / up) * .94 * up / down) * np.kaiser(2 * radius + 1, 9)
            z[h::up] = np.einsum('ij,j->i', windows[off::down][:len(z[h::up])], taps / taps.sum())
        y = z; rate = 16000
    n = rate // 16000
    if n > 1:
        j = np.arange(-24 * n, 24 * n + 1)
        taps = np.sinc(j * .94 / n) * np.kaiser(len(j), 9)
        y = np.convolve(y, taps / taps.sum(), mode='same')[::n]
    return np.rint(32768 * y).clip(-32768, 32767).astype('<i2')

def decode_record(r):
    src = r['src']; path = r['path']
    if src == '092_extra':
        f = os.path.join(AUDIO_092, path)
        b = open(f, 'rb').read()
        ext = os.path.splitext(path)[1].lower()
        if ext == '.wav':
            y = pcm_libritts(b)
        elif ext == '.flac':
            y = pcm_vctk(b)
        else:
            raise ValueError(ext)
    elif src == '085':
        f = os.path.join(AUDIO_085, path)
        b = open(f, 'rb').read()
        if path.endswith('.mp3'):
            y = pcm_mp3(b)
        elif path.endswith('.wav'):
            y = pcm_libritts(b)
        else:
            raise ValueError(path)
    else:
        raise ValueError(src)
    return b, y

def check(q):
    s = q['text']; tokens = [int(x) for x in q['tokens'].split()]
    try:
        b, y = decode_record(q)
    except Exception as e:
        return 'decode_' + type(e).__name__, None
    raw_sha = C.sha_bytes(b)
    if q.get('sha') and raw_sha != q['sha']:
        return 'sha_mismatch', None
    if q.get('pcm'):
        if C.sha_bytes(y.tobytes()) != q['pcm']:
            return 'pcm_mismatch', None
    n = len(y)
    if n <= 320:
        return 'tiny', None
    sec = n / 16000
    if not (0.48 <= sec <= 5.5):
        return 'duration', None
    if not (3 < len(C.canon(s)) / sec < 23):
        return 'rate', None
    v = y.astype(float) / 32768
    rms = float(np.sqrt(np.mean(v * v)))
    peak = float(np.abs(v).max())
    frames = np.sqrt(np.mean(v[:n // 320 * 320].reshape(-1, 320) ** 2, axis=1))
    active = float(np.mean(frames > max(.0015, .15 * rms)))
    edge = float(max(frames[0], frames[-1]) / rms) if rms > 0 else 99
    if rms < .003 or peak >= .999:
        return 'power', None
    if active < .35:
        return 'activity', None
    if edge > .6:
        return 'edge', None
    # ctc consistency same as 092 prepare: token len + repeats <= (seconds*100 + 8)//8  (len(y)//160+8)//8
    if len(tokens) + sum(a == b for a, b in zip(tokens, tokens[1:])) > (n // 160 + 8) // 8:
        return 'ctc', None
    out = dict(q)
    out.update(sha=raw_sha, pcm=C.sha_bytes(y.tobytes()), samples=n, seconds=round(sec, 4), rms=round(rms, 6), peak=round(peak, 6), active=round(active, 4), edge=round(edge, 4))
    return 'pass', out

def main():
    rs = C.rows(os.path.join(C.WORK, 'local_text_pass.csv'))
    print('input', len(rs))
    reasons = collections.Counter(); passed = []
    t0 = time.time()
    for i, r in enumerate(rs):
        st, out = check(r)
        reasons[st] += 1
        if out:
            passed.append(out)
        if i % 300 == 0:
            print(i, round(time.time() - t0, 1), dict(reasons.most_common(8)), flush=True)
    C.save_csv(os.path.join(C.WORK, 'qc_local.csv'), passed)
    C.dump_json(os.path.join(C.WORK, 'qc_local_summary.json'), dict(input=len(rs), passed=len(passed), reasons=dict(reasons)))
    print('done', len(passed), 'reasons', dict(reasons.most_common(20)), 'elapsed', round(time.time() - t0, 1))
    print('by src', collections.Counter(r['src'] for r in passed), 'by source', collections.Counter(r['source'] for r in passed))

if __name__ == '__main__':
    main()
