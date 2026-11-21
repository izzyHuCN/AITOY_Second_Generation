#!/usr/bin/env python3
"""读用户真实录音与元数据，做"失败归因"诊断（只读 english/output/asr-captures）。

不调用 ASR、不开设备、不写 english/。输出到本目录 report-<n>/。

判定口径（保守，宁可标 unknown 也不猜）：
  level     : 说话帧平均电平 < -34 dBFS → 太小（麦克风增益/距离问题）
  endpoint  : 首尾静音比例异常，或末尾 100ms 仍有强能量 → 端点截断/拖尾
  short     : 有效语音 < 0.55s → 太短，CTC 无上下文
  long      : 原始长度 >= 7.9s → 撞 8s 上限，可能被丢弃
  noise     : 说话帧 SNR < 8dB → 噪声压过语音
  silence   : 语音活动 < 0.15 → 基本没说话/没录上
"""
import json, os, sys, wave, hashlib
from array import array

ROOT = r"C:\AITOY_NEW\Second_Generation\english\output\asr-captures"
OUT = os.path.dirname(os.path.abspath(__file__))
FRAME_MS = 20


def db(x):
    import math
    return 20.0 * math.log10(max(x, 1e-9))


def rms(xs):
    if not xs:
        return 0.0
    s = sum(x * x for x in xs)
    return (s / len(xs)) ** 0.5


def analyze(wav_path):
    with wave.open(wav_path, "rb") as w:
        nch, sw, sr, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    xs = array("h")
    xs.frombytes(raw)
    if sw != 2:
        return {"error": f"unexpected sample width {sw}"}
    peak = max((abs(v) for v in xs), default=0)
    full = 32768.0
    flen = max(1, int(sr * FRAME_MS / 1000))
    frames = [xs[i:i + flen] for i in range(0, len(xs) - flen + 1, flen)]
    fr_rms = [rms(f) for f in frames]
    # 噪声底：最安静的 10% 帧
    srt = sorted(fr_rms)
    floor = srt[max(0, int(len(srt) * 0.10) - 1)] if srt else 0.0
    # 说话帧：高于 max(floor*2.5, 峰值帧的 4%)
    thr = max(floor * 2.5, (srt[-1] if srt else 0) * 0.04)
    act = [i for i, v in enumerate(fr_rms) if v > thr]
    speech_rms = rms([v for v in fr_rms if v > thr])
    snr = db(speech_rms) - db(floor)
    lead = (act[0] * FRAME_MS) if act else len(frames) * FRAME_MS
    trail = ((len(frames) - 1 - act[-1]) * FRAME_MS) if act else len(frames) * FRAME_MS
    # 末尾 100ms 强能量 → 可能被截断
    tail = xs[-int(sr * 0.1):] if len(xs) > sr * 0.1 else xs
    tail_db = db(rms(tail))
    clipping = sum(1 for v in xs if abs(v) >= 32700)
    dc = (sum(xs) / len(xs)) if xs else 0.0
    return {
        "sr": sr, "samples": len(xs), "duration_s": round(len(xs) / sr, 3),
        "peak": peak, "peak_dbfs": round(db(peak / full), 2),
        "rms_dbfs": round(db(rms(xs) / full), 2),
        "speech_frame_pct": round(100.0 * len(act) / max(1, len(frames)), 1),
        "speech_dbfs": round(db(speech_rms / full), 2),
        "noise_floor_dbfs": round(db(floor / full), 2),
        "snr_db": round(snr, 1),
        "lead_silence_ms": lead, "trail_silence_ms": trail,
        "tail100_db": round(tail_db, 1),
        "clipping_samples": clipping,
        "dc_offset": round(dc, 1),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def classify(m, meta):
    tags = []
    d = m["duration_s"] * 1000
    speech_ms = d * m["speech_frame_pct"] / 100.0
    if m["speech_frame_pct"] < 15:
        tags.append("silence")
    if speech_ms < 550:
        tags.append("short")
    if m["duration_s"] >= 7.9:
        tags.append("long")
    if m["speech_dbfs"] < -34:
        tags.append("level")
    if m["snr_db"] < 8:
        tags.append("noise")
    if m["lead_silence_ms"] > 900 or m["trail_silence_ms"] > 1200:
        tags.append("endpoint_loose")
    if m["tail100_db"] > (m["noise_floor_dbfs"] + 15) and m["trail_silence_ms"] < 120:
        tags.append("endpoint_cut")
    t = (meta.get("raw_greedy_transcript") or "").strip()
    if not t:
        tags.append("empty_transcript")
    return tags, len(t.split())


def main():
    items = []
    for sess in sorted(os.listdir(ROOT)):
        sd = os.path.join(ROOT, sess)
        if not os.path.isdir(sd):
            continue
        for f in sorted(os.listdir(sd)):
            if not f.endswith(".json"):
                continue
            wav = os.path.join(sd, f[:-5] + ".wav")
            if not os.path.exists(wav):
                continue
            meta = json.load(open(os.path.join(sd, f), encoding="utf-8"))
            m = analyze(wav)
            if "error" in m:
                items.append({"session": sess, "file": f, "error": m["error"]})
                continue
            tags, words = classify(m, meta)
            asr = meta.get("ASR_stats", {})
            items.append({
                "session": sess, "file": f[:-5],
                "duration_s": m["duration_s"], "speech_pct": m["speech_frame_pct"],
                "speech_dbfs": m["speech_dbfs"], "noise_floor_dbfs": m["noise_floor_dbfs"],
                "snr_db": m["snr_db"], "peak_dbfs": m["peak_dbfs"],
                "lead_ms": m["lead_silence_ms"], "trail_ms": m["trail_silence_ms"],
                "tail100_db": m["tail100_db"], "clip": m["clipping_samples"],
                "transcript": meta.get("raw_greedy_transcript"),
                "words": words,
                "asr_ms": asr.get("asr_ms"), "model_ms": asr.get("model_ms"),
                "rtf": round((asr.get("asr_ms") or 0) / max(1.0, m["duration_s"] * 1000), 3),
                "tags": tags,
            })
    os.makedirs(os.path.join(OUT, "report-001"), exist_ok=True)
    p = os.path.join(OUT, "report-001", "captures.json")
    json.dump({"root": ROOT, "count": len(items), "items": items}, open(p, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    # 控制台摘要
    from collections import Counter
    c = Counter(t for it in items for t in it.get("tags", []))
    print(f"utterances: {len(items)}")
    for it in items:
        print(f"{it['file'][-2:]:>3} {it['duration_s']:5.2f}s sp={it['speech_pct']:5.1f}% "
              f"lvl={it['speech_dbfs']:7.1f} snr={it['snr_db']:5.1f} "
              f"lead={it['lead_ms']:5d} trail={it['trail_ms']:5d} rtf={it['rtf']:.2f} "
              f"| {str(it['transcript'])[:34]:<34} | {','.join(it['tags'])}")
    print("tags:", dict(c))
    print("report:", p)


if __name__ == "__main__":
    main()
