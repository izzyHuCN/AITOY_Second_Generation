/* Host PC benchmark for 035 resampler variants (not board timing). */
#include <chrono>
#include <ctime>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include "resampler35.h"

namespace {
const int kEnvL[8] = {4096, 8192, 24576, 12288, 6144, 20480, 10240, 16384};
const int kEnvR[8] = {12288, 6144, 16384, 8192, 4096, 10240, 6144, 8192};

void make_synth(int16_t* out, int frames, uint32_t seed) {
    uint32_t sl = seed ? seed : 0x034C0DEu;
    uint32_t sr = sl ^ 0x5A5A5A5Au;
    for (int n = 0; n < frames; ++n) {
        sl = sl * 1664525u + 1013904223u;
        sr = sr * 1664525u + 1013904223u;
        int32_t rl = static_cast<int32_t>((sl >> 16) & 0x7FFFu) - 16384;
        int32_t rr = static_cast<int32_t>((sr >> 16) & 0x7FFFu) - 16384;
        int el = kEnvL[(n / 1500) & 7];
        int er = kEnvR[((n / 1500) + 3) & 7];
        int32_t l = (rl * el) >> 15;
        int32_t r = (rr * er) >> 15;
        if (l > 32767) l = 32767; if (l < -32768) l = -32768;
        if (r > 32767) r = 32767; if (r < -32768) r = -32768;
        out[2 * n] = static_cast<int16_t>(l);
        out[2 * n + 1] = static_cast<int16_t>(r);
    }
}

struct Result {
    long long total_ns;
    long long max_block_ns;
    double cpu_ns;
    int out_samples;
    uint64_t fnv;
};

Result run_mode(int mode, const int16_t* stereo, int frames, int block_frames, int repeats) {
    const int max_out = (2 * frames + 2) / 3 + 16;
    std::vector<int16_t> out(max_out);
    Result res{};
    res.max_block_ns = 0;
    uint64_t fnv = 0xCBF29CE484222325ULL;
    const int nblocks = (frames + block_frames - 1) / block_frames;
    long long total = 0;
    double cpu_total_ns = 0.0;
    for (int rep = 0; rep < repeats; ++rep) {
        int written = 0;
        std::clock_t cpu0 = std::clock();
        auto t_start = std::chrono::steady_clock::now();
        if (mode == 0) {
            Rs35RefState st; rs35_ref_init(&st, 0, 1.0f);
            for (int b = 0; b < nblocks; ++b) {
                int pos = b * block_frames;
                int n = frames - pos; if (n > block_frames) n = block_frames;
                auto t0 = std::chrono::steady_clock::now();
                int r = rs35_ref_push(&st, stereo + 2 * pos, n, out.data() + written, max_out - written);
                auto t1 = std::chrono::steady_clock::now();
                long long ns = std::chrono::duration_cast<std::chrono::nanoseconds>(t1 - t0).count();
                if (ns > res.max_block_ns) res.max_block_ns = ns;
                if (r < 0) { std::fprintf(stderr, "ref push fail\n"); std::exit(1); }
                written += r;
            }
            auto t0 = std::chrono::steady_clock::now();
            int r = rs35_ref_finish(&st, out.data() + written, max_out - written);
            auto t1 = std::chrono::steady_clock::now();
            long long ns = std::chrono::duration_cast<std::chrono::nanoseconds>(t1 - t0).count();
            if (ns > res.max_block_ns) res.max_block_ns = ns;
            if (r < 0) { std::fprintf(stderr, "ref finish fail\n"); std::exit(1); }
            written += r;
        } else if (mode == 1) {
            Rs35PolyState st; rs35_poly_init(&st, 0, 1.0f);
            for (int b = 0; b < nblocks; ++b) {
                int pos = b * block_frames;
                int n = frames - pos; if (n > block_frames) n = block_frames;
                auto t0 = std::chrono::steady_clock::now();
                int r = rs35_poly_push(&st, stereo + 2 * pos, n, out.data() + written, max_out - written);
                auto t1 = std::chrono::steady_clock::now();
                long long ns = std::chrono::duration_cast<std::chrono::nanoseconds>(t1 - t0).count();
                if (ns > res.max_block_ns) res.max_block_ns = ns;
                if (r < 0) { std::fprintf(stderr, "poly push fail\n"); std::exit(1); }
                written += r;
            }
            auto t0 = std::chrono::steady_clock::now();
            int r = rs35_poly_finish(&st, out.data() + written, max_out - written);
            auto t1 = std::chrono::steady_clock::now();
            long long ns = std::chrono::duration_cast<std::chrono::nanoseconds>(t1 - t0).count();
            if (ns > res.max_block_ns) res.max_block_ns = ns;
            if (r < 0) { std::fprintf(stderr, "poly finish fail\n"); std::exit(1); }
            written += r;
        } else {
            Rs35SymState st; rs35_sym_init(&st, 0, 1.0f);
            for (int b = 0; b < nblocks; ++b) {
                int pos = b * block_frames;
                int n = frames - pos; if (n > block_frames) n = block_frames;
                auto t0 = std::chrono::steady_clock::now();
                int r = rs35_sym_push(&st, stereo + 2 * pos, n, out.data() + written, max_out - written);
                auto t1 = std::chrono::steady_clock::now();
                long long ns = std::chrono::duration_cast<std::chrono::nanoseconds>(t1 - t0).count();
                if (ns > res.max_block_ns) res.max_block_ns = ns;
                if (r < 0) { std::fprintf(stderr, "sym push fail\n"); std::exit(1); }
                written += r;
            }
            auto t0 = std::chrono::steady_clock::now();
            int r = rs35_sym_finish(&st, out.data() + written, max_out - written);
            auto t1 = std::chrono::steady_clock::now();
            long long ns = std::chrono::duration_cast<std::chrono::nanoseconds>(t1 - t0).count();
            if (ns > res.max_block_ns) res.max_block_ns = ns;
            if (r < 0) { std::fprintf(stderr, "sym finish fail\n"); std::exit(1); }
            written += r;
        }
        auto t_end = std::chrono::steady_clock::now();
        std::clock_t cpu1 = std::clock();
        cpu_total_ns += 1e9 * static_cast<double>(cpu1 - cpu0) / static_cast<double>(CLOCKS_PER_SEC);
        total += std::chrono::duration_cast<std::chrono::nanoseconds>(t_end - t_start).count();
        if (rep == 0) {
            res.out_samples = written;
            const uint8_t* p = reinterpret_cast<const uint8_t*>(out.data());
            for (size_t i = 0; i < static_cast<size_t>(written) * 2; ++i) {
                fnv ^= p[i];
                fnv *= 1099511628211ULL;
            }
        }
    }
    res.total_ns = total;
    res.cpu_ns = cpu_total_ns;
    res.fnv = fnv;
    return res;
}
}  // namespace

int main() {
    const int frames = 144000; /* 6 s at 24 kHz */
    std::vector<int16_t> stereo(static_cast<size_t>(frames) * 2);
    make_synth(stereo.data(), frames, 0x034C0DEu);
    rs35_init_tables();
    const int blocks[] = {240, 2400, frames};
    const int reps[] = {50, 10, 2};
    const int out_samples = (2 * frames + 2) / 3;
    std::printf("{\n  \"note\": \"host PC benchmark on synthetic 6 s 24k stereo waveform; not board timing\",\n");
    std::printf("  \"in_frames\": %d, \"out_samples\": %d, \"state_bytes\": {\"ref\": %zu, \"poly\": %zu, \"sym\": %zu},\n",
                frames, out_samples, rs35_ref_state_bytes(), rs35_poly_state_bytes(), rs35_sym_state_bytes());
    std::printf("  \"runs\": [\n");
    bool first = true;
    const char* names[] = {"ref", "poly", "sym"};
    for (int bi = 0; bi < 3; ++bi) {
        Result r[3];
        for (int m = 0; m < 3; ++m) r[m] = run_mode(m, stereo.data(), frames, blocks[bi], reps[bi]);
        for (int m = 0; m < 3; ++m) {
            double ns_block = static_cast<double>(r[m].total_ns) /
                              (static_cast<double>(reps[bi]) * ((frames + blocks[bi] - 1) / blocks[bi] + 1));
            double ns_out = static_cast<double>(r[m].total_ns) /
                            (static_cast<double>(reps[bi]) * r[m].out_samples);
            double cpu_out = r[m].cpu_ns / (static_cast<double>(reps[bi]) * r[m].out_samples);
            double cpu_block = r[m].cpu_ns /
                               (static_cast<double>(reps[bi]) * ((frames + blocks[bi] - 1) / blocks[bi] + 1));
            std::printf("%s    {\"mode\": \"%s\", \"block_frames\": %d, \"repeats\": %d, \"out_samples\": %d, "
                        "\"wall_ns_per_output_sample\": %.2f, \"cpu_ns_per_output_sample\": %.2f, "
                        "\"cpu_ns_per_push_or_finish\": %.1f, \"cpu_ns_per_nominal_block\": %.1f, "
                        "\"fnv\": \"%016llx\"}",
                        first ? "" : ",\n", names[m], blocks[bi], reps[bi], r[m].out_samples,
                        ns_out, cpu_out, ns_block, cpu_block,
                        static_cast<unsigned long long>(r[m].fnv));
            first = false;
        }
    }
    std::printf("\n  ]\n}\n");
    return 0;
}
