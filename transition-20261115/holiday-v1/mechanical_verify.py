"""Freeze/replay fixed engineering checks. Never fixes code or accepts content."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FREEZE = HERE/'DELIVERY_FREEZE.json'
ASSIGNED = ROOT/'harness/en-holiday-verify-001'
COMMANDS = [
    ['transition-20261115/holiday-v1/independent_controls.py', '--out', '{out}/controls'],
    ['transition-20261115/holiday-v1/independent_pipeline.py', '--out', '{out}/pipeline'],
    ['transition-20261115/holiday-v1/independent_native.py', '--out', '{out}/native'],
    ['transition-20261115/holiday-v1/independent_dialogue.py', '--out', '{out}/dialogue'],
    ['transition-20261115/holiday-v1/independent_runtime.py', '--out', '{out}/runtime'],
]


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def inputs():
    paths = set()
    for pattern in ('*.py', '*.ps1', '*.md'):
        paths.update((ROOT/'english').glob(pattern))
    for tree in ('tf-card', 'native', 'models'):
        paths.update(p for p in (ROOT/'english'/tree).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    for name in ('SOURCE_HASHES.json', 'FROZEN_MANIFEST.json', 'requirements-lock.txt', 'build/babytalk_host.dll', 'tools/audio/ffmpeg.exe'):
        paths.add(ROOT/'english'/name)
    paths.update(HERE/p for p in ('independent_controls.py', 'independent_pipeline.py', 'independent_native.py', 'independent_dialogue.py', 'independent_runtime.py', 'review_paths.py', 'mechanical_verify.py', 'ACCEPTANCE.md'))
    paths.add(ROOT/'transition-20261115/IMPLEMENTATION_ORDER.md')
    return sorted(paths)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--freeze', action='store_true')
    ap.add_argument('--out', type=Path)
    args = ap.parse_args()
    if args.freeze:
        if args.out:
            ap.error('--out cannot be used with --freeze')
        if FREEZE.exists():
            raise RuntimeError('Freeze already exists; preserve it, use a new reviewed version rather than overwrite')
        rows = []
        for p in inputs():
            if not p.resolve().is_relative_to(ROOT.resolve()) or p.is_symlink():
                raise RuntimeError('Invalid frozen path')
            rows.append({'path': p.relative_to(ROOT).as_posix(), 'bytes': p.stat().st_size, 'sha256': digest(p)})
        FREEZE.write_text(json.dumps({'task':'EN-HOLIDAY-VERIFY-001','files':rows,'commands':COMMANDS,
                                     'created_at':datetime.datetime.now().astimezone().isoformat(),
                                     'content_accepted':False,'S3_accepted':False},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(json.dumps({'freeze_files':len(rows),'freeze_sha256':digest(FREEZE)}))
        return 0
    if not args.out:
        ap.error('--out required for verification')
    out = args.out.resolve()
    if not (out == ASSIGNED.resolve() or out.is_relative_to(ASSIGNED.resolve()) or out.is_relative_to(HERE/'mechanical-rehearsal')):
        raise RuntimeError('Output outside assigned directory')
    if out.exists() and any(out.iterdir()):
        raise RuntimeError('Output is not empty; preserve first failure, do not overwrite or silently retry')
    out.mkdir(parents=True, exist_ok=True)
    freeze = json.loads(FREEZE.read_text('utf-8'))
    def verify():
        wrong = []
        for row in freeze['files']:
            p = (ROOT/row['path']).resolve()
            if not p.is_relative_to(ROOT.resolve()) or not p.is_file() or p.stat().st_size != row['bytes'] or digest(p) != row['sha256']:
                wrong.append(row['path'])
        return wrong
    before = verify();runs = []
    if not before:
        py = ROOT/'english/.venv/Scripts/python.exe'
        for number, command in enumerate(freeze['commands']):
            if command != COMMANDS[number]:
                raise RuntimeError('Frozen command differs from reviewed command')
            cmd = [str(py), '-B', '-X', 'utf8']+[arg.replace('{out}',str(out)) for arg in command]
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
            proc = subprocess.run(cmd,cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf-8',timeout=120)
            (out/f'command-{number+1}.log').write_text(proc.stdout+proc.stderr,encoding='utf-8')
            runs.append({'command':cmd,'exit_code':proc.returncode,'log':f'command-{number+1}.log'})
            if proc.returncode:
                break
    after = verify()
    output_rows = [{'path':p.relative_to(out).as_posix(),'bytes':p.stat().st_size,'sha256':digest(p)}
                   for p in sorted(out.rglob('*')) if p.is_file() and p.name not in ('DONE.json','output-manifest.json')]
    (out/'output-manifest.json').write_text(json.dumps(output_rows,indent=2)+'\n',encoding='utf-8')
    passed = not before and not after and len(runs)==len(COMMANDS) and all(r['exit_code']==0 for r in runs)
    report = {'task':'EN-HOLIDAY-VERIFY-001','status':'mechanical_complete_pending_review' if passed else 'failed',
              'freeze_sha256':digest(FREEZE),'frozen_files':len(freeze['files']),
              'before_mismatches':before,'after_mismatches':after,'runs':runs,
              'source_modified':bool(after),'content_acceptance':'pending_codex_review',
              'audio_played':False,'microphone_opened':False,'S3_accepted':False,'source_deleted':False}
    (out/'DONE.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='runs'},ensure_ascii=False))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
