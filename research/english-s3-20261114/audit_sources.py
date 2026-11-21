"""Audit fetched source identity and Flash layouts, not inference or board behaviour."""
import csv
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MIB = 1024 * 1024


def read(path):
    return json.loads((ROOT / path).read_text('utf-8'))


def partitions(path):
    text = (ROOT / path).read_text('utf-8')
    rows = []
    for row in csv.reader(io.StringIO(text)):
        if not row or row[0].lstrip().startswith('#'):
            continue
        name, kind, subtype, offset, size = [x.strip() for x in row[:5]]
        def number(value):
            if value.upper().endswith('M'):
                return int(value[:-1]) * MIB
            if value.upper().endswith('K'):
                return int(value[:-1]) * 1024
            return int(value, 0)
        start = number(offset)
        rows.append({'name': name, 'start': start, 'size': number(size), 'end': start + number(size)})
    rows.sort(key=lambda x: x['start'])
    assert all(x['end'] <= y['start'] for x, y in zip(rows, rows[1:])), path
    assert all(x['end'] <= 16 * MIB for x in rows), path
    return rows


def main():
    sources = read('source-index.json')['files']
    hashes = []
    for item in sources:
        data = (ROOT / item['path']).read_bytes()
        blob = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
        hashes.append({'path': item['path'], 'git_blob_matches': blob == item['git_blob_sha'],
                       'expected_git_blob': item['git_blob_sha'], 'actual_git_blob': blob,
                       'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
    # Fail visibly if a transport changed newlines or source text.
    assert all(x['git_blob_matches'] for x in hashes), [x for x in hashes if not x['git_blob_matches']]

    trees = {name: read('metadata/' + file + '-tree.json') for name, file in [
        ('babytalk', 'babytalk'), ('oido', 'oido'), ('ito', 'ito')]}
    def size(repo, path):
        return next(x['size'] for x in trees[repo]['tree'] if x['path'] == path)
    bt = partitions('sources/tlack/babytalk/mpy/boards/SENTRY_S3_STT/partitions-stt.csv')
    ito = partitions('sources/lokutor-ai/ito/esp32/firmware/partitions.csv')
    bt_model = size('babytalk', 'models/citrinet256_int4.mmrt')
    bt_slot = next(x['size'] for x in bt if x['name'] == 'model')
    assert bt_model <= bt_slot
    # One-voice Oido+Ito experiment, a proposed layout, not a built firmware.
    # ASR/LM file lengths come from pinned Git object metadata, not rounded README MB.
    model_a = size('oido', 'models/oido_v2a.tnm')
    model_b = size('oido', 'models/oido_v2b.tnm')
    lm = size('oido', 'models/oido_v2.tlm')
    proposal = {'boot_nvs': 0x10000, 'combined_app': 2 * MIB,
                'asr_a_slot': 8 * MIB, 'lm_slot': 0x140000, 'one_tts_voice_slot': 4 * MIB}
    assert model_a <= proposal['asr_a_slot'] and model_b <= proposal['asr_a_slot'] and lm <= proposal['lm_slot']
    proposed_end = sum(proposal.values())
    assert proposed_end <= 16 * MIB
    # Interface inspection: no model execution is inferred from matching symbols.
    stt = (ROOT / 'sources/tlack/babytalk/components/stt_engine/stt_engine.c').read_text('utf-8')
    header = (ROOT / 'sources/tlack/babytalk/components/stt_engine/stt_engine.h').read_text('utf-8')
    tts = (ROOT / 'sources/tlack/babytalk/components/sanotts/tts_engine.c').read_text('utf-8')
    cmake = (ROOT / 'sources/tlack/babytalk/components/sanotts/CMakeLists.txt').read_text('utf-8')
    checks = {
        'stt_takes_pcm_returns_text': 'const int16_t *pcm' in header and 'char text[STT_TEXT_MAX]' in header,
        'stt_flash_memory_mapped': 'esp_partition_mmap' in stt,
        'stt_release_api_present': 'void stt_engine_close(void)' in stt,
        'tts_accepts_text': 'tts_say(const char *text' in tts,
        'tts_build_stub_detected': 'tts_stub.c' in cmake and 'SANOTTS_SRC' in cmake,
        'pinned_model_fits_bt_partition': bt_model <= bt_slot,
        'ito_stock_three_sets_take_most_flash': max(x['end'] for x in ito) > 15 * MIB,
        'proposed_single_voice_slots_within_16mib': proposed_end <= 16 * MIB,
    }
    assert all(checks.values()), checks
    out = {
        'date': '2026-11-14', 'scope': 'source identities, API/loader inspection and static Flash arithmetic only',
        'source_files': len(hashes), 'source_git_blob_mismatches': 0, 'files': hashes, 'checks': checks,
        'babytalk': {'int4_model_bytes': bt_model, 'model_slot_bytes': bt_slot,
                     'stock_partition_end_bytes': max(x['end'] for x in bt),
                     'stock_unused_flash_bytes': 16 * MIB - max(x['end'] for x in bt),
                     'tts_voice_and_lexicon_readme_approx_bytes': 1900000,
                     'this_is_not_an_actual_combined_link_map': True},
        'oido_ito': {'asr_a_bytes': model_a, 'asr_b_bytes': model_b, 'lm_bytes': lm,
                     'ito_stock_partition_end_bytes': max(x['end'] for x in ito),
                     'proposed_slots': proposal, 'proposed_end_bytes': proposed_end,
                     'proposed_unused_bytes': 16 * MIB - proposed_end,
                     'requirements_unproven': ['combined app fits 2MiB', 'chosen voice fits 4MiB',
                                               'real single-phase internal RAM', 'ASR teardown/TTS initialization',
                                               'audio DMA and SD coexistence', 'OTA/update design']},
        'model_downloaded': False, 'asr_executed': False, 'tts_executed': False,
        'firmware_compiled': False, 'board_tested': False, 'product_feasibility_accepted': False,
    }
    (ROOT / 'source-and-budget-audit.json').write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'source_files': len(hashes), 'git_mismatches': 0, 'static_checks': len(checks),
                      'static_passed': sum(checks.values()), 'bt_model_bytes': bt_model,
                      'one_voice_proposal_spare_bytes': 16 * MIB - proposed_end,
                      'board_tested': False}, ensure_ascii=False))


if __name__ == '__main__':
    main()
