#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include "sha256_65.h"

// Shared pure policy for 065 overlap. Board and host both use these rules.
// - PauseCandidate endpoint rules are NOT changed: 55 quiet 20 ms blocks = 1100 ms.
// - A single speculative run per recording round is launched at the 6th quiet block
//   (120 ms: P7 100 ms right margin + resampler pending-output margin) after the last
//   block with rms >= 0.006; the snapshot is the finalized 16k prefix only.
// - Any later block with rms >= 0.006, invalid gate, audio fault, cancel, round change,
//   timeout or worker failure invalidates the speculative result.
// - Before reuse, the final full-input path must prove: same round/token/seed/model tag,
//   identical raw prefix bytes, identical P7 trim bounds/floor, identical feature frame
//   count and SHA-256, legal worker result, no cancel/invalid/timeout. Otherwise discard
//   and run the complete original chain on the final input.
namespace ov65 {
constexpr int kQuietBlocksEndpoint = 55;
// 6 quiet blocks = 120 ms: P7 right margin is 100 ms; the extra ~20 ms covers the
// 24k->16k resampler's pending output so the prefix contains only finalized samples
// (never a zero-padded resampler_finish tail that future input could alter).
constexpr int kLaunchQuietBlocks = 6;
constexpr int kMaxFrames601 = 601;
constexpr int kMaxSamples = 96000;
constexpr int kSpecTimeoutMs = 3000;
constexpr int kFinalWaitMs = 600;
constexpr int kReapTimeoutMs = 2500;

struct SpecKey {
    uint64_t gen = 0;
    int token = -1;
    int seed = 0;
    int model_tag = 0;
    int prefix_n = 0;
    int trim_a = -1, trim_b = -1, floor_x1000 = 0;
    int frames = 0;
    uint8_t feature_sha[32] = {};
};

struct ResultFields {
    int32_t status = -1, winner = 0, offer = 0, call = 0, verifier = 0, group = 0, blocked = 0, frames = 0;
    int32_t primary_offer = 0, secondary_offer = 0, reason = 0;
};

struct VerifyInput {
    bool enabled = false;
    bool posted = false;
    bool invalidated = false;
    bool cancelled = false;
    bool timedout = false;
    bool worker_failed = false;
    bool worker_done = false;
    int worker_rc = -1;
    uint64_t current_gen = 0;
    int current_token = -1;
    int current_seed = 0;
    int current_model_tag = 0;
    int final_n = 0;
    const int16_t* final_pcm = nullptr;
    const int16_t* snapshot = nullptr;
    int final_trim_a = -1, final_trim_b = -1, final_floor_x1000 = 0;
    int final_frames = 0;
    const uint8_t* final_feature_sha = nullptr;
    const SpecKey* key = nullptr;
    const ResultFields* result = nullptr;
    int group_expected = -1;  // 0..60 if checked, -1 skip (host policy can pass)
};

struct VerifyDecision {
    bool reuse = false;
    const char* reason = "NOT_EVALUATED";
};

inline const char* reason_name(const VerifyDecision& d) { return d.reason; }

inline VerifyDecision verify_final(const VerifyInput& v) {
    VerifyDecision d{};
    if (!v.enabled) { d.reason = "DISABLED"; return d; }
    if (!v.posted || !v.key) { d.reason = "NOT_POSTED"; return d; }
    if (v.cancelled) { d.reason = "CANCELLED"; return d; }
    if (v.invalidated) { d.reason = "INVALIDATED_LATE_OR_FAULT"; return d; }
    if (v.timedout) { d.reason = "TIMEOUT"; return d; }
    if (v.worker_failed || !v.worker_done || v.worker_rc != 0) { d.reason = "WORKER_FAIL"; return d; }
    if (v.current_gen != v.key->gen) { d.reason = "ROUND_GEN"; return d; }
    if (v.current_token != v.key->token) { d.reason = "ROUND_TOKEN"; return d; }
    if (v.current_seed != v.key->seed || v.current_model_tag != v.key->model_tag) { d.reason = "MODEL_SEED"; return d; }
    if (!v.final_pcm || !v.snapshot || !v.final_feature_sha) { d.reason = "NULL_INPUT"; return d; }
    if (v.key->prefix_n <= 0 || v.key->prefix_n > kMaxSamples || v.final_n < v.key->prefix_n) { d.reason = "LENGTH"; return d; }
    if (v.key->trim_a < 0 || v.key->trim_b <= v.key->trim_a || v.key->trim_b > v.key->prefix_n) { d.reason = "SPEC_TRIM_RANGE"; return d; }
    if (memcmp(v.final_pcm, v.snapshot, size_t(v.key->prefix_n) * sizeof(int16_t)) != 0) { d.reason = "RAW_PREFIX"; return d; }
    if (v.final_trim_a != v.key->trim_a || v.final_trim_b != v.key->trim_b || v.final_floor_x1000 != v.key->floor_x1000) { d.reason = "TRIM"; return d; }
    if (v.final_trim_b > v.key->prefix_n) { d.reason = "TRIM_AFTER_PREFIX"; return d; }
    if (v.final_frames != v.key->frames || v.final_frames < 1 || v.final_frames > kMaxFrames601) { d.reason = "FEATURE_FRAMES"; return d; }
    if (!sha65::equal(v.final_feature_sha, v.key->feature_sha)) { d.reason = "FEATURE_SHA"; return d; }
    if (!v.result) { d.reason = "NO_RESULT"; return d; }
    const ResultFields& r = *v.result;
    if (r.status != 0 || r.winner < 1 || r.winner > 1000) { d.reason = "RESULT_STATUS_WINNER"; return d; }
    if (r.offer != 0 && r.offer != 1) { d.reason = "RESULT_OFFER"; return d; }
    if (r.frames != (v.final_frames + 1) / 2) { d.reason = "RESULT_FRAMES"; return d; }
    if (v.group_expected >= 0 && r.group != v.group_expected) { d.reason = "RESULT_GROUP"; return d; }
    if (r.blocked != 0 && r.blocked != 1 && r.blocked != 2) { d.reason = "RESULT_BLOCKED"; return d; }
    // Final generation re-check: any cancel/clear between the checks above and adoption must fail.
    if (v.current_gen != v.key->gen) { d.reason = "ROUND_GEN_RECHECK"; return d; }
    d.reuse = true;
    d.reason = "OK";
    return d;
}

// Capture policy helper: decides whether to launch on the current block.
// quiet = gate.speech && gate.last ? (gate.elapsed - gate.last) : 0.
inline bool should_launch(int quiet_blocks, bool speech, bool peak, int last_block,
                          bool already_posted, bool invalidated, bool enabled) {
    return enabled && !already_posted && !invalidated && speech && peak && last_block > 0 &&
           quiet_blocks == kLaunchQuietBlocks;
}

inline bool invalidates_on_block(bool posted, float rms) {
    return posted && rms >= 0.006f;
}
}  // namespace ov65
