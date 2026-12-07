"""Read-only, bounded-memory TF retrieval candidate using reviewed science cues."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

MAX_RECORD_BYTES = 4096
MAX_ENTRIES = 8192
MAX_BANK_BYTES = MAX_RECORD_BYTES * MAX_ENTRIES
MAX_QUERY_BYTES = 512
ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
SOURCE = ROOT / 'harness/harness-content-r3-20261205'
LOADER = ROOT / 'harness/zcode-retrieval-r2-20261205/prototype/package_loader.py'


def normalize_words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+", text.lower().replace('\u2019', "'")))


def read_records(path: Path):
    total = 0
    with path.open('rb') as handle:
        for number in range(MAX_ENTRIES + 1):
            raw = handle.readline(MAX_RECORD_BYTES + 1)
            if not raw:
                return
            if number == MAX_ENTRIES or len(raw) > MAX_RECORD_BYTES:
                raise ValueError('bank limit exceeded')
            total += len(raw)
            if total > MAX_BANK_BYTES or not raw.endswith(b'\n'):
                raise ValueError('truncated or oversized record')
            row = json.loads(raw)
            if not isinstance(row, dict):
                raise ValueError('record is not an object')
            if not isinstance(row.get('id'), str) or len(row['id']) > 24:
                raise ValueError('invalid entry id')
            if not isinstance(row.get('topic'), str) or len(row['topic']) > 24:
                raise ValueError('invalid topic id')
            if not isinstance(row.get('followup'), bool):
                raise ValueError('invalid followup flag')
            sources = row.get('sources')
            if not isinstance(sources, list) or len(sources) > 4 or any(not isinstance(url, str) for url in sources):
                raise ValueError('invalid sources')
            if not isinstance(row.get('answer'), str) or len(row['answer']) > 420:
                raise ValueError('invalid answer')
            groups = row.get('match_any')
            if not isinstance(groups, list) or not 1 <= len(groups) <= 12:
                raise ValueError('invalid cue groups')
            for group in groups:
                if not isinstance(group, list) or not 1 <= len(group) <= 6:
                    raise ValueError('invalid cue group')
                if any(not isinstance(word, str) or not re.fullmatch('[a-z]+', word) for word in group):
                    raise ValueError('invalid cue token')
            yield row


class StreamBank:
    """At most one decoded record and two tied IDs retained during lookup."""

    def __init__(self, folder: Path):
        self.path = folder / 'science-bank.jsonl'
        with (folder / 'BANK_MANIFEST.json').open('rb') as handle:
            manifest_raw = handle.read(8193)
        if len(manifest_raw) > 8192:
            raise ValueError('manifest exceeds limit')
        manifest = json.loads(manifest_raw)
        if manifest.get('format') != 'm31-science-stream-candidate-v1':
            raise ValueError('unsupported bank format')
        if self.path.stat().st_size != manifest['bytes']:
            raise ValueError('bank size mismatch')
        digest = hashlib.sha256()
        with self.path.open('rb') as handle:
            for block in iter(lambda: handle.read(65536), b''):
                digest.update(block)
        if digest.hexdigest() != manifest['sha256']:
            raise ValueError('bank SHA mismatch')
        count = sum(1 for _ in read_records(self.path))
        if count != manifest['entries']:
            raise ValueError('bank entry count mismatch')

    def lookup(self, text: str, active_topic: str | None = None) -> dict:
        if len(text.encode('utf-8')) > MAX_QUERY_BYTES:
            return {'decision': 'query.too_long', 'id': None}
        words = normalize_words(text)
        best = None
        best_score = 0
        tied_ids = []
        scanned = 0
        for row in read_records(self.path):
            scanned += 1
            if row['followup'] and row['topic'] != active_topic:
                continue
            score = max((len(group) for group in row['match_any'] if set(group) <= words), default=0)
            if score > best_score:
                best, best_score, tied_ids = row, score, [row['id']]
            elif score and score == best_score and row['id'] not in tied_ids:
                tied_ids = (tied_ids + [row['id']])[:2]
        if not best:
            return {'decision': 'retrieval.missing', 'id': None, 'scanned': scanned}
        if len(tied_ids) > 1:
            return {'decision': 'retrieval.ambiguous', 'id': None, 'candidates': tied_ids, 'scanned': scanned}
        return {'decision': 'retrieval.match', 'id': best['id'], 'topic': best['topic'],
                'answer': best['answer'], 'sources': best['sources'], 'scanned': scanned}


def build():
    spec = importlib.util.spec_from_file_location('capacity_science_loader', LOADER)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    pack, report = module.load_science_pack(SOURCE)
    if not report.ok or not report.manifest_checked:
        raise ValueError(report.as_dict())
    rows = []
    for topic in pack.topics:
        for entry in [topic] + topic.followups:
            rows.append({'id': entry.id, 'topic': topic.id, 'followup': entry is not topic,
                         'match_any': entry.match_any, 'answer': entry.answer, 'sources': entry.sources})
    folder = OUT / 'candidate-bank'
    folder.mkdir(exist_ok=True)
    data = b''.join((json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n').encode() for row in rows)
    (folder / 'science-bank.jsonl').write_bytes(data)
    manifest = {'format': 'm31-science-stream-candidate-v1', 'entries': len(rows),
                'topics': len(pack.topics), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
                'source_sha256': pack.sha256, 'source': str(SOURCE),
                'limits': {'entries': MAX_ENTRIES, 'record_bytes': MAX_RECORD_BYTES, 'query_bytes': MAX_QUERY_BYTES}}
    (folder / 'BANK_MANIFEST.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    bank = StreamBank(folder)
    cases = [
        ('Why is the sky blue?', None, 'C01'),
        ('What makes the sky blue?', None, 'C01'),
        ('Why is the bluebird blue?', None, None),
        ('I have a blue shirt.', None, None),
        ('Why is Bluey blue?', None, None),
        ('Why is space dark?', 'C01', 'C01.F2'),
        ('Why is space dark?', None, None),
        ('sunset', 'C01', 'C01.F1'),
        ('x' * 513, None, None),
    ]
    results = []
    for text, context, expected in cases:
        actual = bank.lookup(text, context)
        results.append({'text': text, 'active_topic': context, 'expected_id': expected,
                        'actual': actual, 'ok': actual['id'] == expected})
    result = {'ok': all(row['ok'] for row in results), 'cases': results,
              'entries_unchanged': all(row['answer'] == pack.by_id[row['id']].answer for row in rows),
              'manifest': manifest}
    (OUT / 'PROTOTYPE_RESULTS.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'ok': result['ok'], 'cases': len(results), 'entries': len(rows), 'bytes': len(data)}))
    if not result['ok']:
        raise SystemExit(1)


if __name__ == '__main__':
    build()

