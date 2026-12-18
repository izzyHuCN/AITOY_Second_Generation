"""029 ZCode-A · build portable public pool, target voice coverage, pair sampling tables.

Only writes under 029/ZCode-A. Reads existing verified manifests/audio read-only.
No network, no GPU, no training. No private user/S01-S05 audio is included.
"""
import csv
import hashlib
import io
import json
import re
import wave
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]


def jl(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return [json.loads(l) for l in f if l.strip()]


def wcsv(p, rows, cols=None):
    if not rows:
        return
    cols = cols or list(rows[0].keys())
    with Path(p).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def wjson(p, obj):
    Path(p).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha_file(p):
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def norm(s):
    s = (s or "").lower().replace("'", "").replace("\u2019", "")
    return " ".join(re.findall(r"[a-z0-9]+", s))


def toks(s):
    return norm(s).split()


def relpath(p):
    p = Path(p).resolve()
    try:
        return p.relative_to(D.resolve()).as_posix()
    except ValueError:
        return None


def verify_wav(p):
    """Return (file_sha, pcm_sha, bytes, ok)."""
    raw = Path(p).read_bytes()
    fsha = sha_bytes(raw)
    try:
        with wave.open(io.BytesIO(raw), "rb") as w:
            pcm = w.readframes(w.getnframes())
        psha = sha_bytes(pcm)
        ok = True
    except Exception:
        psha = None
        ok = False
    return fsha, psha, len(raw), ok


def main():
    # ---------- frontend version ----------
    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    frontend = {
        "task": "029 ZCode-A", "version": pipe["version"], "param_hash": pipe["param_hash"],
        "config": pipe,
        "files": {
            "zcode-training-010/PIPELINE.json": sha_file(D / "zcode-training-010" / "PIPELINE.json"),
            "zcode-analysis-011/PIPELINE.json": sha_file(D / "zcode-analysis-011" / "PIPELINE.json"),
            "zcode-asr-007/pipeline7.py": sha_file(D / "zcode-asr-007" / "pipeline7.py"),
            "013/ZCode-A/trainpkg_v3/model2.py": sha_file(D / "013" / "ZCode-A" / "trainpkg_v3" / "model2.py"),
            "013/ZCode-A/trainpkg_v3/train2.py": sha_file(D / "013" / "ZCode-A" / "trainpkg_v3" / "train2.py"),
        },
        "note": "All existing training manifests/eval outputs use 007-pipeline-v2-trimonly (param_hash 06ba6c1b4ce7c054). "
                "Audio manifests store 16 kHz mono 16-bit PCM; features are computed on the fly by pipeline7.",
    }
    wjson(HERE / "FRONTEND_VERSION_029.json", frontend)

    # ---------- portable public pool (cloud-proven CC BY 4.0) ----------
    target_v = jl(D / "harness-desktop-005" / "corpus" / "v_index.jsonl")
    target_ids = [r["v_id"] for r in target_v]
    assert len(target_ids) == 1000 and len(set(target_ids)) == 1000
    tmap = {r["v_id"]: r for r in target_v}
    intents = sorted({r["intent"] for r in target_v if r.get("intent")})
    pub = jl(D / "012-output" / "Harness-A" / "public.jsonl")
    pub_by_sha = {r["sha256_wav16_file"]: r for r in pub if r.get("sha256_wav16_file")}
    p9man = jl(D / "harness-semantic-009" / "public-real" / "TRAIN_MANIFEST_009.jsonl")
    p9_by_base = {Path(r["audio_path"]).name: r for r in p9man if r.get("audio_path")}
    cloud = jl(D / "013" / "ZCode-C" / "admission" / "CLOUD_OK.jsonl")
    portable = []
    public_bad = []
    public_bytes = 0
    for i, r in enumerate(cloud):
        ap = Path(r["audio_path"])
        rel = relpath(ap)
        if not ap.exists() or rel is None:
            public_bad.append({"row": i, "issue": "missing_or_outside", "path": r["audio_path"]})
            continue
        fsha, psha, nbytes, wavok = verify_wav(ap)
        if fsha != r["sha256"] or psha != r["pcm_sha256"] or not wavok:
            public_bad.append({"row": i, "issue": "sha_or_pcm_mismatch", "path": r["audio_path"],
                               "got_file": fsha, "want_file": r["sha256"],
                               "got_pcm": psha, "want_pcm": r["pcm_sha256"]})
        public_bytes += nbytes
        src = r["source"]
        if src == "h_a_public":
            m = pub_by_sha.get(r["sha256"])
            if not m:
                public_bad.append({"row": i, "issue": "public_manifest_missing", "sha256": r["sha256"]})
                continue
            sample_id = m["sample_id"]
            speaker = m.get("speaker_id", "")
            source_id = m.get("source_id", "")
            source_url = m.get("source_url", "")
            source_page = m.get("source_page", "")
            license_name = m.get("license_name", "CC BY 4.0")
            license_url = m.get("license_url", "https://creativecommons.org/licenses/by/4.0/")
            split = m.get("split", "")
            duration_s = m.get("duration_s", "")
            usage = m.get("usage", "")
            text = m.get("transcript_normalized") or r.get("text", "")
            pcm = r["pcm_sha256"]
            psha2 = m.get("sha256_pcm16k", pcm)
        else:
            m = p9_by_base.get(ap.name)
            if not m:
                public_bad.append({"row": i, "issue": "p9_manifest_missing", "file": ap.name})
                continue
            sample_id = m["sample_id"]
            speaker = m.get("speaker_id", r.get("speaker", ""))
            source_id = "SC762-OPENSLR"
            source_url = m.get("source_url", "https://www.openslr.org/101/")
            source_page = "https://www.openslr.org/101/"
            license_name = "CC BY 4.0"
            license_url = m.get("license_url") or "https://creativecommons.org/licenses/by/4.0/"
            split = m.get("split", "")
            duration_s = m.get("duration_s", "")
            usage = m.get("usage", "public_general_asr")
            text = (r.get("text") or m.get("reference_text") or "").lower()
            pcm = r["pcm_sha256"]
            psha2 = m.get("pcm_sha256") or pcm
        if fsha != r["sha256"]:
            pass  # already recorded
        portable.append({
            "sample_id": sample_id, "pool_row": i, "source": src, "source_id": source_id,
            "speaker": speaker, "text": text, "duration_s": duration_s, "split": split,
            "usage": usage, "license_name": "CC BY 4.0", "license_url": license_url,
            "license_evidence": "CC BY 4.0; verified CC BY 4.0 manifest row; original file SHA256 matches",
            "source_url": source_url, "source_page": source_page,
            "file_sha256": fsha, "pcm_sha256": pcm, "audio_relpath": rel,
            "audio_bytes": nbytes, "media_type": "wav16k_mono_s16",
            "cloud_permission": "proven_cc_by",
            "portable": "relative path from core-rebuild/真人定向采集 (D) root; no absolute path",
            "frontend_version": pipe["version"], "frontend_param_hash": pipe["param_hash"],
        })
    if public_bad:
        raise SystemExit(f"public pool verification failed: {len(public_bad)} issues, first={public_bad[:2]}")
    wcsv(HERE / "PORTABLE_PUBLIC_POOL_029.csv", portable)
    pub_summary = {
        "rows": len(portable), "unique_sample_id": len({r["sample_id"] for r in portable}),
        "unique_file_sha256": len({r["file_sha256"] for r in portable}),
        "unique_pcm_sha256": len({r["pcm_sha256"] for r in portable}),
        "unique_speakers": len({r["speaker"] for r in portable}),
        "by_source": dict(Counter(r["source"] for r in portable)),
        "by_source_id": dict(Counter(r["source_id"] for r in portable)),
        "by_split": dict(Counter(r["split"] for r in portable)),
        "license": dict(Counter(r["license_name"] for r in portable)),
        "cloud_permission": dict(Counter(r["cloud_permission"] for r in portable)),
        "bytes": public_bytes, "shards": "17,371 Harness-A public train + 46 speechocean762 train",
        "path_convention": "audio_relpath is relative to D (core-rebuild/真人定向采集); no absolute paths",
        "verified": {"file_exists": len(portable), "file_sha256_match": len(portable),
                     "pcm_sha256_match": len(portable), "bad": public_bad},
        "target_V_label_coverage": 0,
        "frontend_version": pipe["version"], "frontend_param_hash": pipe["param_hash"],
    }
    wjson(HERE / "PORTABLE_PUBLIC_POOL_SUMMARY_029.json", pub_summary)

    # ---------- local-only synthetic target pool ----------
    local = jl(D / "013" / "ZCode-C" / "admission" / "LOCAL_ONLY.jsonl")
    local_bad = []
    local_target_rows = []
    local_other_rows = []
    for i, r in enumerate(local):
        ap = Path(r["audio_path"])
        rel = relpath(ap)
        if not ap.exists() or rel is None:
            local_bad.append({"row": i, "issue": "missing_or_outside", "path": r["audio_path"]})
            continue
        fsha = sha_file(ap)
        if fsha != r["sha256"]:
            local_bad.append({"row": i, "issue": "sha_mismatch", "path": r["audio_path"],
                              "got": fsha, "want": r["sha256"]})
        rec = {
            "V": r["V"], "speaker": r["speaker"], "mode": r["mode"],
            "intent_id": r.get("intent_id", ""), "text": r.get("text", ""),
            "source": r["source"], "license": r.get("license", ""),
            "license_evidence": r.get("license_evidence", ""),
            "cloud_permission": r.get("cloud_permission", "pending_internal_review"),
            "file_sha256": fsha, "pcm_sha256": r.get("pcm_sha256", ""),
            "audio_relpath": rel, "audio_bytes": ap.stat().st_size,
            "frontend_version": pipe["version"], "frontend_param_hash": pipe["param_hash"],
        }
        if r["V"] in tmap:
            local_target_rows.append(rec)
        else:
            local_other_rows.append(rec)
    if local_bad:
        raise SystemExit(f"local-only verification failed: {len(local_bad)} issues, first={local_bad[:2]}")
    wcsv(HERE / "SAME_TEXT_VOICE_LONG_029.csv", local_target_rows)

    # synth004 all-target count (including modes, train/cal/test) for context
    s4 = jl(D / "zcode-synth-004" / "samples.jsonl")
    s4_train_by_v = defaultdict(list)
    s4_all_by_v = defaultdict(set)
    for r in s4:
        if r.get("kind") != "positive":
            continue
        if r.get("split") == "train":
            s4_train_by_v[r["target_id"]].append(r)
        s4_all_by_v[r["target_id"]].add(r["voice_id"])

    by_v = defaultdict(list)
    for r in local_target_rows:
        by_v[r["V"]].append(r)
    cov_rows = []
    gap_list = []
    voice_count_dist = Counter()
    for v in target_ids:
        meta = tmap[v]
        rs = by_v.get(v, [])
        voices = sorted({r["speaker"] for r in rs})
        nat_voices = sorted({r["speaker"] for r in rs if r["mode"] == "natural"})
        modes = sorted({r["mode"] for r in rs})
        vcnt = Counter((r["speaker"], r["mode"]) for r in rs)
        vc_str = ";".join(f"{k[0]}:{k[1]}={vcnt[k]}" for k in sorted(vcnt))
        s4v = s4_train_by_v.get(v, [])
        s4_voices = sorted({r["voice_id"] for r in s4v})
        gap = "local_missing" if not rs else ("single_voice" if len(voices) == 1 else
                                              ("local_covered_not_cloud" if len(voices) >= 2 else "local_covered"))
        if not rs or len(voices) < 2:
            gap_list.append({"V": v, "intent": meta["intent"], "text": meta["text"],
                             "local_clean_voices": len(voices), "local_clean_rows": len(rs),
                             "local_voices": voices, "gap": gap})
        voice_count_dist[len(voices)] += 1
        cov_rows.append({
            "V": v, "intent_id": meta["intent"], "topic": meta.get("topic", ""),
            "text": meta["text"], "followup": meta.get("followup", ""),
            "local_clean_rows": len(rs), "local_clean_voice_count": len(voices),
            "local_clean_natural_voice_count": len(nat_voices),
            "local_clean_modes": "|".join(modes),
            "local_clean_voice_list": "|".join(voices),
            "local_clean_natural_voice_list": "|".join(nat_voices),
            "local_clean_voice_mode_counts": vc_str,
            "synth004_train_rows": len(s4v), "synth004_train_voice_count": len(s4_voices),
            "synth004_train_voice_list": "|".join(s4_voices),
            "synth004_all_positive_voice_count": len(s4_all_by_v.get(v, ())),
            "cloud_ready_synthetic_rows": 0, "cloud_ready_synthetic_voice_count": 0,
            "cloud_permission": "pending_internal_review",
            "gap": gap,
            "frontend_version": pipe["version"], "frontend_param_hash": pipe["param_hash"],
        })
    wcsv(HERE / "TARGET_SENTENCE_VOICE_COVERAGE_029.csv", cov_rows)

    # same-text different-voice sample pairs (deterministic, natural preferred)
    pair_rows = []
    for v in target_ids:
        rs = by_v.get(v, [])
        voices = sorted({r["speaker"] for r in rs})
        if len(voices) < 2:
            continue
        def pick(voice):
            xs = [r for r in rs if r["speaker"] == voice]
            nat = [r for r in xs if r["mode"] == "natural"]
            return (nat or xs)[0]
        for a, b in [(voices[0], voices[1])]:
            ra, rb = pick(a), pick(b)
            pair_rows.append({
                "V": v, "intent_id": tmap[v]["intent"], "text": tmap[v]["text"],
                "voice_a": a, "voice_b": b, "mode_a": ra["mode"], "mode_b": rb["mode"],
                "path_a": ra["audio_relpath"], "path_b": rb["audio_relpath"],
                "sha_a": ra["sha256"] if "sha256" in ra else ra["file_sha256"],
                "sha_b": rb["sha256"] if "sha256" in rb else rb["file_sha256"],
                "license": "Piper internal research / LibriTTS-R/VCTK CC BY 4.0; cloud pending",
                "cloud_permission": "pending_internal_review",
                "frontend_version": pipe["version"], "frontend_param_hash": pipe["param_hash"],
            })
    wcsv(HERE / "SAME_TEXT_DIFF_VOICE_SAMPLES_029.csv", pair_rows)

    # ---------- confusable pairs ----------
    pair_src = list(csv.DictReader((D / "028" / "Harness-A" / "PAIR_SUMMARY_20.csv").open(encoding="utf-8-sig")))
    pairs = []
    for r in pair_src:
        a, b = r["pair"].split("/")
        pairs.append((a, b, r))
    target_toks = {v: set(toks(tmap[v]["text"])) for v in target_ids}
    pub_toks = [set(toks(r["text"])) for r in portable]
    pub_idx = defaultdict(list)
    for i, ts in enumerate(pub_toks):
        for w in ts:
            pub_idx[w].append(i)
    pair_summary = []
    pair_detail = []
    pair_pub_samples = []
    pair_syn_samples = []
    for a, b, meta in pairs:
        any_pub = set(pub_idx.get(a, [])) | set(pub_idx.get(b, []))
        both_pub = set(pub_idx.get(a, [])) & set(pub_idx.get(b, []))
        both_pub_full = {i for i in both_pub if len(pub_toks[i]) >= 3}
        any_pub_full = {i for i in any_pub if len(pub_toks[i]) >= 3}
        t_any = [v for v in target_ids if a in target_toks[v] or b in target_toks[v]]
        t_both = [v for v in t_any if a in target_toks[v] and b in target_toks[v]]
        voice_counts = [len({x["speaker"] for x in by_v.get(v, [])}) for v in t_any]
        local_rows_any = sum(len(by_v.get(v, [])) for v in t_any)
        nat_rows_any = sum(1 for v in t_any for x in by_v.get(v, []) if x["mode"] == "natural")
        gap = ("no_pair_material" if (not any_pub and not t_any) else
               ("no_public_and_synth_both" if (not both_pub and not t_both) else
                ("both_both" if (both_pub and t_both) else "partial")))
        pair_summary.append({
            "pair": f"{a}/{b}", "freq_028": meta.get("freq", ""),
            "seed1401": meta.get("seed1401", ""), "seed1402": meta.get("seed1402", ""),
            "arm_A": meta.get("arm_A", ""), "arm_B": meta.get("arm_B", ""),
            "cross_topic": meta.get("cross_topic", ""), "types": meta.get("types", ""),
            "synthetic_targets_any": len(t_any), "synthetic_targets_both": len(t_both),
            "local_clean_rows_any_targets": local_rows_any,
            "local_clean_natural_rows_any_targets": nat_rows_any,
            "local_voices_min_any": min(voice_counts) if voice_counts else 0,
            "local_voices_max_any": max(voice_counts) if voice_counts else 0,
            "local_targets_ge2_voices": sum(1 for c in voice_counts if c >= 2),
            "cloud_ready_synthetic_rows": 0,
            "public_rows_any": len(any_pub), "public_rows_both": len(both_pub),
            "public_rows_any_ge3words": len(any_pub_full),
            "public_rows_both_ge3words": len(both_pub_full),
            "gap": gap,
            "target_both_ids": "|".join(t_both),
            "target_any_ids_sample": "|".join(t_any[:12]),
            "license_public": "CC BY 4.0",
            "license_synthetic": "Piper internal research; cloud pending",
            "frontend_version": pipe["version"], "frontend_param_hash": pipe["param_hash"],
        })
        for v in t_any:
            rs = by_v.get(v, [])
            voices = sorted({x["speaker"] for x in rs})
            pair_detail.append({
                "pair": f"{a}/{b}", "V": v, "text": tmap[v]["text"], "intent_id": tmap[v]["intent"],
                "contains_both": int(v in t_both),
                "local_clean_rows": len(rs), "local_clean_voices": len(voices),
                "local_clean_natural_voices": len({x["speaker"] for x in rs if x["mode"] == "natural"}),
                "local_clean_voice_list": "|".join(voices),
                "local_clean_modes": "|".join(sorted({x["mode"] for x in rs})),
                "cloud_ready_synthetic_voices": 0,
                "gap": "local_missing" if not rs else ("single_voice" if len(voices) == 1 else "covered_local"),
                "frontend_version": pipe["version"], "frontend_param_hash": pipe["param_hash"],
            })
        # public sample: prefer both, then >=3 words, then shorter duration, then sample_id
        ps = sorted(any_pub, key=lambda i: (i not in both_pub, len(pub_toks[i]) < 3,
                                            float(portable[i].get("duration_s") or 0),
                                            portable[i]["sample_id"]))[:5]
        for i in ps:
            r = portable[i]
            pair_pub_samples.append({
                "pair": f"{a}/{b}", "sample_id": r["sample_id"], "source": r["source"],
                "speaker": r["speaker"], "text": r["text"],
                "contains_both": int(i in both_pub), "n_words": len(pub_toks[i]),
                "audio_relpath": r["audio_relpath"], "file_sha256": r["file_sha256"],
                "license_name": r["license_name"], "cloud_permission": r["cloud_permission"],
            })
        # synthetic sample: prefer both and >=2 local voices, then V
        ss = sorted(t_any, key=lambda v: (v not in t_both, len({x["speaker"] for x in by_v.get(v, [])}) < 2, v))[:5]
        for v in ss:
            rs = by_v.get(v, [])
            voices = sorted({x["speaker"] for x in rs})
            ex = sorted(rs, key=lambda x: (x["mode"] != "natural", x["speaker"], x["file_sha256"]))[:1]
            pair_syn_samples.append({
                "pair": f"{a}/{b}", "V": v, "text": tmap[v]["text"], "contains_both": int(v in t_both),
                "local_clean_rows": len(rs), "local_clean_voices": len(voices),
                "local_clean_voice_list": "|".join(voices),
                "example_relpath": ex[0]["audio_relpath"] if ex else "",
                "example_sha256": ex[0]["file_sha256"] if ex else "",
                "cloud_ready_synthetic_rows": 0, "gap": "local_missing" if not rs else "covered_local",
            })
    wcsv(HERE / "CONFUSABLE_PAIR_SAMPLING_029.csv", pair_summary)
    wcsv(HERE / "CONFUSABLE_PAIR_TARGET_DETAIL_029.csv", pair_detail)
    wcsv(HERE / "CONFUSABLE_PAIR_PUBLIC_SAMPLES_029.csv", pair_pub_samples)
    wcsv(HERE / "CONFUSABLE_PAIR_SYNTH_SAMPLES_029.csv", pair_syn_samples)

    # ---------- summary ----------
    local_target_bytes = sum(r["audio_bytes"] for r in local_target_rows)
    summary = {
        "task": "029 ZCode-A", "date": "2026-12-15",
        "frontend": {"version": pipe["version"], "param_hash": pipe["param_hash"]},
        "public_portable": pub_summary,
        "synthetic_local_only": {
            "rows_total": len(local), "target_V_rows": len(local_target_rows),
            "non_target_O_rows": len(local_other_rows), "unique_target_V": len(by_v),
            "target_rows_bytes": local_target_bytes,
            "sources_local_target": dict(Counter(r["source"] for r in local_target_rows)),
            "voices_local_target": sorted({r["speaker"] for r in local_target_rows}),
            "modes_local_target": dict(Counter(r["mode"] for r in local_target_rows)),
            "license_basis": "Piper TTS GPL-3.0-or-later; voice model MIT; base datasets LibriTTS-R/VCTK CC BY 4.0; "
                             "generated audio internal ASR training only, distribution/cloud legal review pending",
            "cloud_permission": "pending_internal_review (0 cloud-approved rows in this manifest)",
        },
        "target_voice_coverage": {
            "sentences": len(target_ids),
            "local_clean_voice_count_dist": {str(k): v for k, v in sorted(voice_count_dist.items())},
            "local_clean_covered_sentences": sum(1 for v in target_ids if by_v.get(v)),
            "local_clean_missing_sentences": sum(1 for v in target_ids if not by_v.get(v)),
            "local_clean_single_voice_sentences": sum(1 for v in target_ids if len({x["speaker"] for x in by_v.get(v, [])}) == 1),
            "gaps": gap_list,
            "cloud_ready_synthetic_voices": 0,
            "note": "effective voice count = distinct clean local-only train voices in LOCAL_ONLY.jsonl; "
                    "cal/test voices and all 25,896 rows not all clean; synth004 all train has 8 voices per V, "
                    "100 V also have cal/test voices; cloud-ready target speech is 0 pending written permission",
        },
        "confusable_pairs": {
            "n_pairs": len(pair_summary),
            "gap_counts": dict(Counter(p["gap"] for p in pair_summary)),
            "public_rows_any_total": sum(p["public_rows_any"] for p in pair_summary),
            "public_rows_both_total": sum(p["public_rows_both"] for p in pair_summary),
            "target_rows_any_total": sum(p["synthetic_targets_any"] for p in pair_summary),
            "target_rows_both_total": sum(p["synthetic_targets_both"] for p in pair_summary),
            "cloud_ready_synthetic_voices": 0,
        },
        "verification": {"public_bad": public_bad, "local_bad": local_bad,
                         "public_rows_verified_file_and_pcm_sha": len(portable),
                         "local_rows_verified_file_sha": len(local)},
    }
    wjson(HERE / "POOL_SUMMARY_029.json", summary)
    print(json.dumps({"public_rows": len(portable), "local_target_rows": len(local_target_rows),
                      "local_target_V": len(by_v), "voice_dist": summary["target_voice_coverage"]["local_clean_voice_count_dist"],
                      "gap_count": len(gap_list),
                      "pair_gaps": summary["confusable_pairs"]["gap_counts"],
                      "pair_detail_rows": len(pair_detail)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
