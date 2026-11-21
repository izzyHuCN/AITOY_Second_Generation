"""Read-only engineering/archival handoff checks. Never accepts human experience."""
import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text('utf-8-sig'))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    allowed = [(ROOT / 'harness/en-migration-001').resolve(), (STATE / 'independent-audit').resolve()]
    if not any(out.is_relative_to(p) for p in allowed):raise ValueError('Output outside assigned directory')
    checks = []
    def ck(name, ok, details=None):
        checks.append({'name': name, 'pass': bool(ok), 'details': details})
    try:
        cp = read(STATE / 'MIGRATION_RECORD.json')
        ck('direction_english_babytalk', cp['direction'] == 'BabyTalk English offline PC demo')
        ck('destination_private_approved', cp['archive_repository'] == 'izzyHuCN/aitoy-archive' and cp['archive_private'] is True)
        package = read(STATE / 'archive-work/package.json')
        verified = read(STATE / 'archive-work/remote-verification.json')
        ck('remote_archive_fully_read_back', verified.get('verified') and not verified.get('sample_only'))
        ck('archive_source_count_exact', verified['full_members_verified'] == package['source_files'])
        ck('archive_source_bytes_exact', verified['full_bytes_verified'] == package['source_bytes'])
        ck('package_receipt_binding', hashlib.sha256((STATE / 'archive-work/package.json').read_bytes()).hexdigest() == verified['package_sha256'])
        ck('archive_volume_limits', all(x['bytes'] <= 512*1024*1024 for x in package['parts']))
        bad = []
        for path in (ROOT / 'english').glob('*.py'):
            text = path.read_text('utf-8-sig')
            if re.search(r'from\s+base_child|import\s+base_child|harness[/\\]+sg-|work[/\\]+codex-|software_next[/\\]+029|AITOY-Next-Lab', text):
                bad.append(path.name)
        ck('no_legacy_runtime_references', not bad, bad)
        index = read(ROOT / 'english/tf-card/index.json')
        ck('library_24_topics_72_questions', len(index['entries']) == 24 and sum(len(x['questions']) for x in index['entries']) == 72)
        content_bad = []
        base = (ROOT / 'english/tf-card').resolve()
        for item in index['entries']:
            p = (base / item['path']).resolve()
            if not p.is_relative_to(base) or hashlib.sha256(p.read_bytes()).hexdigest() != item['sha256']:content_bad.append(item['answer_id'])
        ck('external_answer_identity', not content_bad, content_bad)
        native = read(STATE / 'independent-native/RESULT.json')
        ck('independent_real_wav_asr', native['real_wav_asr']['exact_reference'])
        ck('independent_real_new_text_tts', native['new_text_tts']['nonzero_pcm'] and not native['new_text_tts']['reference_audio_replayed'])
        ck('pc_and_board_evidence_separate', cp['board_tested'] is False)
        ck('human_trial_not_inferred_from_engineering', cp['human_trial_accepted'] is False or cp.get('human_trial_review_record') is not None)
    except Exception as exc:
        checks.append({'name': 'check_error', 'pass': False, 'details': type(exc).__name__ + ': ' + str(exc)})
    report = {'task': 'EN-MIGRATION-001', 'status': 'mechanical_complete' if all(x['pass'] for x in checks) else 'failed',
              'checks': checks, 'failures': [x for x in checks if not x['pass']], 'source_edited': False,
              'source_deleted': False, 'child_experience_accepted': False, 'board_accepted': False}
    out.mkdir(parents=True, exist_ok=True)
    (out / 'DONE.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': report['status'], 'checks': len(checks), 'failures': report['failures']}, ensure_ascii=False))
    return 0 if not report['failures'] else 1


if __name__ == '__main__':raise SystemExit(main())
