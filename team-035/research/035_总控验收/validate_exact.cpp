/* 035 ZCode-D: PC C++ verification of exported F20000 X1W1 on replay20 1014 trimmed PCMs.
 * Checks: weight bind; full-frame count (logmel frames == 1+max(L,400)/160 and X1 rows=ceil(frames/2));
 * C++ logp vs PyTorch reference max abs diff / argmax; K32 C++ top global index vs Q replay20 top. */
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <vector>
#include "acoustic_chain.h"
#include "x1_model.h"
#include "host_decode034.h"

static const int MAX_FEAT = 1700, MAX_OUT = 801;

static std::vector<std::string> split_tab(const std::string& s) {
    std::vector<std::string> out; std::string cur;
    for (char c : s) {
        if (c == '\t') { out.push_back(cur); cur.clear(); }
        else if (c != '\r') cur.push_back(c);
    }
    out.push_back(cur);
    return out;
}

int main(int argc, char** argv) {
    if (argc < 7) { fprintf(stderr, "usage: validate_f20000_035 <weights.bin> <manifest.tsv> <pcm_i16.bin> <torch_logp_f32.bin> <out.json> <out.csv>\n"); return 2; }
    std::ifstream wf(argv[1], std::ios::binary);
    std::vector<uint8_t> wraw((std::istreambuf_iterator<char>(wf)), std::istreambuf_iterator<char>());
    uint64_t wfnv = host_fnv(host_fnv_init(), wraw.data(), wraw.size());
    x1::Weights w;
    if (!x1::bind_weights(wraw.data(), wraw.size(), &w)) { fprintf(stderr, "bind_weights failed\n"); return 2; }
    ac::acoustic_init();
    std::ifstream pf(argv[3], std::ios::binary), lf(argv[4], std::ios::binary);
    pf.clear(); pf.seekg(0, std::ios::beg);
    pf.seekg(0, std::ios::end); size_t pb = (size_t)pf.tellg(); pf.seekg(0, std::ios::beg);
    std::vector<int16_t> pcm_buf(pb / 2);
    pf.read((char*)pcm_buf.data(), (std::streamsize)(pcm_buf.size() * 2));
    lf.seekg(0, std::ios::end); size_t lb = (size_t)lf.tellg(); lf.seekg(0, std::ios::beg);
    std::vector<float> lp_buf(lb / 4);
    lf.read((char*)lp_buf.data(), (std::streamsize)(lp_buf.size() * 4));
    std::ifstream mf(argv[2]);
    std::string line;
    std::getline(mf, line);
    auto hdr = split_tab(line);
    std::map<std::string, int> col;
    for (int i = 0; i < (int)hdr.size(); ++i) col[hdr[i]] = i;
    auto need = [&](const char* k) { if (!col.count(k)) { fprintf(stderr, "missing column %s\n", k); exit(2); } return col[k]; };
    int c_idx = need("idx"), c_group = need("group"), c_id = need("id"), c_sha = need("pcm_sha256");
    int c_trim_s = need("trim_samples"), c_frames = need("frames"), c_rows = need("logp_rows");
    int c_poff = need("pcm_offset_samples"), c_pofft = need("pcm_samples");
    int c_loff = need("logp_offset_floats"), c_lflo = need("logp_floats");
    int c_etop = need("expected_top_global"), c_eid = need("expected_top_id");
    int c_ehit = need("expected_hit"), c_eexact = need("expected_exact"), c_eact = need("expected_action");
    std::vector<float> feat((size_t)MAX_FEAT * 40);
    std::vector<float> conv1((size_t)64 * MAX_OUT), conv2((size_t)96 * MAX_OUT);
    std::vector<float> gfwd((size_t)MAX_OUT * 64), grev((size_t)MAX_OUT * 64), logp((size_t)MAX_OUT * 29);
    std::ofstream csv(argv[6]);
    csv << "idx,group,id,pcm_sha256,frames,tout,logp_max_abs_diff,logp_mean_abs_diff,argmax_mismatch_frames,"
           "cpp_exact_g1,expected_top_global,expected_top_id,top_match,decode_ok,expected_action\n";
    long total = 0, frames_ok = 0, rows_ok = 0, finite_ok = 0, top_match = 0, decode_ok_n = 0, ref_top_match = 0;
    long argmax_total = 0, argmax_mismatch = 0;
    double max_abs_diff_global = 0.0, sum_mean_diff = 0.0;
    long same_hit = 0, exact = 0, correct_conf = 0, wrong_conf = 0;
    long n_human = 0, n_reg = 0;
    std::vector<std::string> mismatch_examples;
    while (std::getline(mf, line)) {
        if (line.empty() || line[0] == '\r') continue;
        auto f = split_tab(line);
        if ((int)f.size() < (int)hdr.size()) continue;
        int idx = std::stoi(f[c_idx]);
        std::string group = f[c_group], id = f[c_id], sha = f[c_sha];
        int trim_samples = std::stoi(f[c_trim_s]);
        int exp_frames = std::stoi(f[c_frames]);
        int exp_rows = std::stoi(f[c_rows]);
        long p_off = std::stol(f[c_poff]);
        long lp_off = std::stol(f[c_loff]);
        int exp_top = std::stoi(f[c_etop]);
        const int16_t* pcm = pcm_buf.data() + p_off;
        int frames = ac::logmel_16k(pcm, trim_samples, 0, feat.data(), MAX_FEAT);
        x1::Buffers b;
        memset(&b, 0, sizeof(b));
        b.conv1 = conv1.data(); b.conv2 = conv2.data(); b.gru_fwd = gfwd.data(); b.gru_rev = grev.data(); b.logp = logp.data();
        int tout = x1::forward(feat.data(), frames, frames, &w, &b);
        bool f_ok = (frames == exp_frames);
        bool r_ok = (tout == exp_rows);
        const float* ref = lp_buf.data() + lp_off;
        double maxd = 0.0, sumd = 0.0;
        long arg_mis = 0;
        bool fin = true;
        if (tout > 0) {
            for (int t = 0; t < tout; ++t) {
                int amax_c = 0, amax_r = 0;
                float vmax_c = -1e30f, vmax_r = -1e30f;
                for (int v = 0; v < 29; ++v) {
                    float a = logp[(size_t)t * 29 + v];
                    float r = ref[(size_t)t * 29 + v];
                    if (!std::isfinite(a)) fin = false;
                    double d = std::fabs((double)a - (double)r);
                    if (d > maxd) maxd = d;
                    sumd += d;
                    if (a > vmax_c) { vmax_c = a; amax_c = v; }
                    if (r > vmax_r) { vmax_r = r; amax_r = v; }
                }
                argmax_total++;
                if (amax_c != amax_r) { arg_mis++; argmax_mismatch++; }
            }
        }
        HostDec hd;
        int dr = host_decode(logp.data(), tout, &hd);
        bool tm = (hd.g1 == exp_top);
        HostDec hdr;
        int drr = host_decode(ref, tout, &hdr);
        bool tm_ref = (drr == 0 && hdr.g1 == exp_top);
        ref_top_match += tm_ref ? 1 : 0;
        bool dok = (dr == 0);
        total++;
        if (f_ok) frames_ok++;
        if (r_ok) rows_ok++;
        if (fin) finite_ok++;
        if (tm) top_match++;
        if (dok) decode_ok_n++;
        if (maxd > max_abs_diff_global) max_abs_diff_global = maxd;
        sum_mean_diff += (tout > 0 ? sumd / ((double)tout * 29.0) : 0.0);
        if (group == "S01" || group == "S02" || group == "S03" || group == "S04") {
            n_human++;
            int hit = std::stoi(f[c_ehit]), ex = std::stoi(f[c_eexact]);
            same_hit += hit; exact += ex;
            if (f[c_eact] == "confirm") { if (hit) correct_conf++; else wrong_conf++; }
        } else n_reg++;
        if (!tm || !f_ok || !r_ok || !dok) {
            if (mismatch_examples.size() < 40) {
                char buf[512];
                snprintf(buf, sizeof(buf), "idx=%d group=%s id=%s frames=%d/%d tout=%d/%d top=%d/%d maxdiff=%.6g action=%s",
                         idx, group.c_str(), id.c_str(), frames, exp_frames, tout, exp_rows,
                         hd.g1, exp_top, maxd, f[c_eact].c_str());
                mismatch_examples.push_back(buf);
            }
        }
        char row[1024];
        snprintf(row, sizeof(row), "%d,%s,%s,%s,%d,%d,%.9g,%.9g,%ld,%d,%d,%s,%d,%d,%s\n",
                 idx, group.c_str(), id.c_str(), sha.c_str(), frames, tout, maxd,
                 tout > 0 ? sumd / ((double)tout * 29.0) : 0.0, arg_mis,
                 hd.g1, exp_top, f[c_eid].c_str(), tm ? 1 : 0, dok ? 1 : 0, f[c_eact].c_str());
        csv << row;
    }
    csv.close();
    FILE* fj = fopen(argv[5], "wb");
    fprintf(fj, "{\n");
    fprintf(fj, "  \"weights\": {\"bytes\": %zu, \"fnv\": \"%016llX\"},\n", wraw.size(), (unsigned long long)wfnv);
    fprintf(fj, "  \"total_items\": %ld, \"human_800\": %ld, \"regression_214\": %ld,\n", total, n_human, n_reg);
    fprintf(fj, "  \"full_frames_ok\": %ld, \"logp_rows_ok\": %ld, \"logp_finite_ok\": %ld,\n", frames_ok, rows_ok, finite_ok);
    fprintf(fj, "  \"logp_max_abs_diff_global\": %.9g, \"logp_mean_of_item_mean_abs_diff\": %.9g,\n",
            max_abs_diff_global, total ? sum_mean_diff / total : 0.0);
    fprintf(fj, "  \"argmax_frames_total\": %ld, \"argmax_mismatch_frames\": %ld,\n", argmax_total, argmax_mismatch);
    fprintf(fj, "  \"k32_top_match\": %ld, \"k32_top_mismatch\": %ld, \"decode_ok\": %ld,\n", top_match, total - top_match, decode_ok_n);
    fprintf(fj, "  \"k32_top_match_on_torch_ref_logp\": %ld, \"k32_top_mismatch_on_torch_ref_logp\": %ld,\n", ref_top_match, total - ref_top_match);
    fprintf(fj, "  \"expected_top_match_fraction\": %.6f,\n", total ? (double)top_match / total : 0.0);
    fprintf(fj, "  \"replay20_expected_counts_from_manifest\": {\"same_answer\": %ld, \"exact\": %ld, \"correct_confirm\": %ld, \"wrong_confirm\": %ld},\n",
            same_hit, exact, correct_conf, wrong_conf);
    fprintf(fj, "  \"mismatch_examples\": [");
    for (size_t i = 0; i < mismatch_examples.size(); ++i) {
        fprintf(fj, "%s\"%s\"", i ? ", " : "", mismatch_examples[i].c_str());
    }
    fprintf(fj, "],\n  \"note\": \"human_metrics_from_matching_tops assumes every item where C++ top_global matches Q replay20 top keeps replay20 hit/exact/action labels; mismatch list shows any divergences\"\n}\n");
    fclose(fj);
    printf("total=%ld frames_ok=%ld rows_ok=%ld finite=%ld top_match=%ld top_mismatch=%ld maxdiff=%.6g argmax_mismatch=%ld/%ld decode_ok=%ld hit=%ld exact=%ld conf=%ld/%ld reg=%ld\n",
           total, frames_ok, rows_ok, finite_ok, top_match, total - top_match, max_abs_diff_global,
           argmax_mismatch, argmax_total, decode_ok_n, same_hit, exact, correct_conf, wrong_conf, n_reg);
    return (total > 0 && frames_ok == total && rows_ok == total && finite_ok == total) ? 0 : 1;
}

