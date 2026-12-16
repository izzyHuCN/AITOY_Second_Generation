"""Standalone frozen front end (007-pipeline-v2-trimonly semantics).

PCM int16 -> optional DC removal -> energy VAD trim -> optional pad -> log-mel 40
(n_fft 512, hop 160, win 400) -> per-utterance mean/std. No external paths.
"""
import math
import re
import wave

import numpy as np
import torch

SR = 16000
CHARS = [" ", "'"] + list("abcdefghijklmnopqrstuvwxyz")
CHAR_ID = {c: i + 1 for i, c in enumerate(CHARS)}
VOCAB = ["<blank>"] + CHARS


def normalize(text):
    text = text.lower().replace("\u2019", "'")
    text = re.sub(r"[^a-z' ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def encode(text):
    return [CHAR_ID[c] for c in normalize(text) if c in CHAR_ID]


def label_repeats(label):
    return sum(1 for a, b in zip(label, label[1:]) if a == b)


def conv_len(n):
    # X1 strides are 2,1. Kept for external evaluation compatibility.
    return (n+1)//2


def mel_filterbank(n_mels=40, n_fft=512, sr=SR):
    def hz_to_mel(f):
        return 2595.0 * math.log10(1.0 + f / 700.0)

    def mel_to_hz(m):
        return 700.0 * (10.0 ** (m / 2595.0) - 1.0)

    mels = np.linspace(hz_to_mel(0), hz_to_mel(sr / 2), n_mels + 2)
    hz = mel_to_hz(mels)
    bins = np.floor((n_fft + 1) * hz / sr).astype(int)
    fb = np.zeros((n_mels, n_fft // 2 + 1), dtype=np.float32)
    for m in range(n_mels):
        left, center, right = bins[m], bins[m + 1], bins[m + 2]
        for k in range(left, center):
            if center > left:
                fb[m, k] = (k - left) / (center - left)
        for k in range(center, right):
            if right > center:
                fb[m, k] = (right - k) / (right - center)
    return fb


_FB = torch.from_numpy(mel_filterbank())
_WIN = torch.hann_window(400)


def logmel(pcm):
    x = torch.from_numpy(np.asarray(pcm, dtype=np.float32) / 32768.0)
    if len(x) < 400:
        x = torch.cat([x, torch.zeros(400 - len(x))])
    spec = torch.stft(x, n_fft=512, hop_length=160, win_length=400, window=_WIN,
                      center=True, pad_mode="constant", return_complex=True)
    power = spec.real.square() + spec.imag.square()
    mel = torch.log(_FB @ power + 1e-6).transpose(0, 1)
    mel = (mel - mel.mean(0, keepdim=True)) / (mel.std(0, keepdim=True) + 1e-5)
    return mel.contiguous()


def _rms_frames(x, frame):
    n = len(x) // frame
    if n == 0:
        return None
    return np.sqrt(np.mean((x[: n * frame].reshape(n, frame).astype(np.float32) / 32768.0) ** 2, axis=1))


def trim(pcm, cfg):
    t = cfg["trim"]
    if not t["enable"]:
        return pcm, 0, len(pcm)
    frame = int(SR * t["frame_ms"] / 1000)
    rms = _rms_frames(pcm, frame)
    if rms is None:
        return pcm, 0, len(pcm)
    thr = max(t["abs_floor_rms"], float(rms.max()) * t["peak_factor"])
    idx = np.flatnonzero(rms > thr)
    if not len(idx):
        return pcm, 0, len(pcm)
    margin = int(SR * t["margin_ms"] / 1000)
    a = max(0, idx[0] * frame - margin)
    b = min(len(pcm), (idx[-1] + 1) * frame + margin)
    return pcm[a:b], a, b


def pad(pcm, cfg):
    p = cfg["pad"]
    if not p["enable"] or not p["ms"]:
        return pcm, 0
    n = int(SR * p["ms"] / 1000)
    return np.concatenate([np.zeros(n, dtype=np.int16), pcm, np.zeros(n, dtype=np.int16)]), n


def process(pcm, cfg):
    pcm = np.asarray(pcm, dtype=np.int16)
    if cfg["dc_removal"]:
        pcm = (pcm.astype(np.float32) - float(pcm.mean())).astype(np.int16)
    trimmed, a, b = trim(pcm, cfg)
    padded, padn = pad(trimmed, cfg)
    feat = logmel(padded)
    return {"feat": feat, "raw_samples": int(len(pcm)), "trim": [int(a), int(b)],
            "pad_samples": int(padn), "frames": int(feat.shape[0])}


def read_wav(path):
    with wave.open(str(path), "rb") as w:
        if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (1, 2, SR):
            raise ValueError("expect 16 kHz mono PCM16")
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").copy()
