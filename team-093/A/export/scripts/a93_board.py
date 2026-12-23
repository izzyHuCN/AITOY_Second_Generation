"""093-A board timeline recomputation from the frozen 092 measurements.
Read-only on 092. Nothing here is a new measurement: every number is either a
recorded 092 value or an arithmetic projection that names its assumption."""
import csv, json
from pathlib import Path

A = Path(__file__).resolve().parents[2]
D0 = A.parents[1]
SRC = D0 / "092/control/local/measurements.jsonl"
BUILD = A / "work/build"
TARGET_MS = 1800.0
CHUNK = 16
CHUNK_SAMPLES = 20480
CHUNK_TAIL = 20520   # samples from the stream start that complete chunk j: 20480*j+20520

def rows():
    out = []
    for line in SRC.read_bytes().splitlines():
        j = json.loads(line)
        if j["mode"] == 1:
            out.append(j)
    return sorted(out, key=lambda r: r["sample"])

def main():
    table = []
    for j in rows():
        b, p, e, v = j["board"], j["board"]["profile"], j["board"]["extra"], j["board"]["voice"]
        nf = b["frames"]
        full = (nf - 1) // CHUNK
        last_j = full - 1
        crop_len = b["crop_b"] - b["crop_a"]
        last_active = b["last_ms"] * 16
        feed_work = p["feed_with_wait_us"] - p["wait_for_pcm_us"]
        trial_rel = v["early_ms"] - b["last_ms"] if v["early_ms"] else None
        if last_j >= 0:
            need = b["crop_a"] + CHUNK_SAMPLES * last_j + CHUNK_TAIL
            audio_rel = need / 16.0 - b["last_ms"]
            chunk_work = (e["last_chunk_rel_us"] / 1000.0 - trial_rel) if trial_rel is not None else None
            gain = max(0.0, trial_rel - audio_rel) if trial_rel is not None else 0.0
        else:
            need, audio_rel, chunk_work, gain = None, None, None, 0.0
        ready = b["ready_us"] / 1000.0
        model = (trial_rel + chunk_work + p["finish_us"] / 1000.0 + p["decode_tail_us"] / 1000.0
                 + b["rank_us"] / 1000.0) if (trial_rel is not None and chunk_work is not None) else None
        disc = sum(x["work_us"] + x["reset_us"] for x in b["discarded"]) / 1000.0
        table.append(dict(
            sample=j["sample"], frames=nf, crop_a=b["crop_a"], crop_b=b["crop_b"], crop_len=crop_len,
            last_ms=b["last_ms"], last_active_sample=last_active,
            committed_samples=p["committed_samples"], frames_before_final=e["frames_before_final"],
            full_chunks=full, last_full_chunk=last_j, last_full_chunk_need=need,
            audio_ready_rel_ms=None if audio_rel is None else round(audio_rel, 1),
            trial_publish_rel_ms=trial_rel, trials=v["starts"], rejected=v["attempt"],
            first_chunk_rel_ms=None if e["first_chunk_rel_us"] < -1e15 else round(e["first_chunk_rel_us"] / 1000.0, 1),
            last_chunk_rel_ms=None if e["last_chunk_rel_us"] < -1e15 else round(e["last_chunk_rel_us"] / 1000.0, 1),
            last_chunk_work_ms=None if chunk_work is None else round(chunk_work, 1),
            feed_work_ms=round(feed_work / 1000.0, 1), finish_ms=round(p["finish_us"] / 1000.0, 1),
            decode_tail_ms=round(p["decode_tail_us"] / 1000.0, 1), rank_ms=round(b["rank_us"] / 1000.0, 1),
            encoder_ms=round(e["encoder_us"] / 1000.0, 1), frontend_ms=round(e["frontend_us"] / 1000.0, 1),
            wait_for_pcm_ms=round(p["wait_for_pcm_us"] / 1000.0, 1),
            discarded_ms=round(disc, 1), discards=len(b["discarded"]),
            ready_ms=round(ready, 1), model_ready_ms=None if model is None else round(model, 1),
            unexplained_ms=None if model is None else round(ready - model, 1),
            structural_gain_ms=round(gain, 1),
            projected_ready_ms=round(ready - gain, 1),
            must_save_ms=round(max(0.0, ready - TARGET_MS), 1),
            projected_must_save_ms=round(max(0.0, ready - gain - TARGET_MS), 1),
        ))
    slow = max(table, key=lambda r: r["ready_ms"])
    summary = dict(
        source=str(SRC.relative_to(D0)), target_ms=TARGET_MS,
        samples=len(table),
        slowest=dict(sample=slow["sample"], ready_ms=slow["ready_ms"], must_save_ms=slow["must_save_ms"],
                     structural_gain_ms=slow["structural_gain_ms"],
                     projected_ready_ms=slow["projected_ready_ms"],
                     projected_must_save_ms=slow["projected_must_save_ms"]),
        under_target_now=sum(1 for r in table if r["ready_ms"] < TARGET_MS),
        under_target_projected=sum(1 for r in table if r["projected_ready_ms"] < TARGET_MS),
        note="structural_gain_ms is the earlier availability of the audio that completes the last full chunk; it is a projection from recorded 092 values, not a measurement",
    )
    with (BUILD / "board_timeline.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0]))
        w.writeheader()
        w.writerows(table)
    (BUILD / "board_timeline.json").write_text(json.dumps(dict(summary=summary, rows=table), indent=2, ensure_ascii=False), encoding="utf8")
    for r in table:
        print(r["sample"], r["frames"], "ready", r["ready_ms"], "trial+", r["trial_publish_rel_ms"],
              "audio+", r["audio_ready_rel_ms"], "gain", r["structural_gain_ms"],
              "proj", r["projected_ready_ms"], "must", r["must_save_ms"], "->", r["projected_must_save_ms"],
              "unexpl", r["unexplained_ms"])
    print(json.dumps(summary, ensure_ascii=False))

if __name__ == "__main__":
    main()
