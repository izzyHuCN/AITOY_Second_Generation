import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import diagnose_captures as D
SESS = "bae5b5400d3241e2aa006cf7d64d34c9"
sd = os.path.join(D.ROOT, SESS)
items = []
for f in sorted(os.listdir(sd)):
    if not f.endswith(".json"):
        continue
    meta = json.load(open(os.path.join(sd, f), encoding="utf-8"))
    m = D.analyze(os.path.join(sd, f[:-5] + ".wav"))
    tags, words = D.classify(m, meta)
    asr = meta.get("ASR_stats", {})
    items.append({"file": f[:-5], "duration_s": m["duration_s"], "speech_pct": m["speech_frame_pct"],
        "speech_dbfs": m["speech_dbfs"], "noise_floor_dbfs": m["noise_floor_dbfs"], "snr_db": m["snr_db"],
        "peak_dbfs": m["peak_dbfs"], "lead_ms": m["lead_silence_ms"], "trail_ms": m["trail_silence_ms"],
        "clip": m["clipping_samples"], "transcript": meta.get("raw_greedy_transcript"),
        "asr_ms": asr.get("asr_ms"), "model_ms": asr.get("model_ms"),
        "rtf": round((asr.get("asr_ms") or 0) / max(1.0, m["duration_s"] * 1000), 3), "tags": tags,
        "meta_keys": sorted(meta.keys())})
out = os.path.join(D.OUT, "report-002")
os.makedirs(out, exist_ok=True)
json.dump({"root": sd, "count": len(items), "items": items},
          open(os.path.join(out, "captures.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for it in items:
    print("%10s %5.2fs sp=%5.1f%% lvl=%6.1f snr=%5.1f lead=%4d trail=%4d rtf=%.2f | %s | %s" % (
        it["file"][-8:], it["duration_s"], it["speech_pct"], it["speech_dbfs"], it["snr_db"],
        it["lead_ms"], it["trail_ms"], it["rtf"], it["transcript"], ",".join(it["tags"])))
print("keys:", items[0]["meta_keys"])
print("report:", os.path.join(out, "captures.json"))
