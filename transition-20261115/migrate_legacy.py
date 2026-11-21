"""Frozen, bounded legacy archival. Never deletes files or prints credentials."""
import argparse
import base64
import gzip
import hashlib
import io
import json
import os
import re
import subprocess
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = Path(__file__).resolve().parent
OUT = STATE / 'archive-work'
REPO = 'izzyHuCN/aitoy-archive'
TAG = 'second-generation-zh-20261115-v1'
API = 'https://api.github.com/repos/' + REPO
CHUNK = 512 * 1024 * 1024
ACTIVE_ROOT = {'AGENTS.md', 'HANDOVER.md', 'STATUS.md', 'README.md',
               'CONTINUE_BABYTALK_ENGLISH.md', 'HARNESS_TASK_EN_MIGRATION_001.md'}
SECRET = re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|'
                    rb'\bsk-[A-Za-z0-9_-]{25,}|\bAKIA[A-Z0-9]{16}\b|'
                    rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)')


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.writing')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temp.replace(path)


def read(path):
    return json.loads(path.read_text('utf-8-sig'))


def hash_file(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def safe_relative(name):
    p = Path(name)
    if p.is_absolute() or '..' in p.parts or ':' in name or '\\' in name:
        raise ValueError('Unsafe archive member')
    return name


def candidates():
    snap = read(STATE / 'legacy-root-snapshot.json')
    for x in snap['files']:
        yield x['relative_path'], ROOT / x['snapshot']
    for label in ['harness', 'previews', 'software_next', 'work', 'reviews', 'voice-evaluation', '$root', '%SystemDrive%']:
        base = ROOT / label
        if not base.exists():
            continue
        for parent, dirs, files in os.walk(base, followlinks=False):
            dirs[:] = [d for d in dirs if not (label == 'harness' and Path(parent) == base and not d.startswith('sg-'))]
            for name in files:
                p = Path(parent) / name
                yield p.relative_to(ROOT).as_posix(), p


def classify(path, source):
    parts = Path(path).parts
    if any(x.startswith('.venv') or x == 'venv' or x.startswith('venv-') for x in parts) or '__pycache__' in parts or source.suffix.lower() in {'.pyc', '.pyo'}:
        return 'rebuildable_environment_or_cache'
    if source.is_symlink() or (hasattr(os.path, 'isjunction') and os.path.isjunction(source)):
        return 'external_link_hold'
    lower = source.name.lower()
    if lower in {'.env', '.credentials', 'credentials.json', 'id_rsa', 'id_ed25519'} or source.suffix.lower() in {'.pem', '.key', '.pfx', '.p12'}:
        return 'sensitive_name_hold'
    return 'archive'


def inventory():
    if (OUT / 'inventory.json').exists():
        print('Inventory already frozen; verify or resume, never overwrite', flush=True)
        return
    rows, excluded = [], []
    seen = set()
    for name, p in candidates():
        safe_relative(name)
        if name in seen:
            raise ValueError('Duplicate logical path ' + name)
        seen.add(name)
        reason = classify(name, p)
        if reason != 'archive':
            excluded.append({'path': name, 'bytes': p.stat().st_size, 'reason': reason})
            continue
        h = hashlib.sha256(); sensitive = False; tail = b''
        with p.open('rb') as f:
            for b in iter(lambda: f.read(4 * 1024 * 1024), b''):
                h.update(b)
                if SECRET.search(tail + b):sensitive = True
                tail = b[-256:]
        if sensitive:
            excluded.append({'path': name, 'bytes': p.stat().st_size, 'reason': 'credential_pattern_hold_no_value_printed'})
            continue
        rows.append({'path': name, 'source': str(p), 'bytes': p.stat().st_size, 'sha256': h.hexdigest()})
        if len(rows) % 300 == 0:
            print(json.dumps({'inventoried': len(rows), 'bytes': sum(x['bytes'] for x in rows)}), flush=True)
    for env_name, env_path in [('sg-retrieval-006', 'harness/sg-retrieval-006/.venv'),
                               ('sg-voice-017-asr', 'harness/sg-voice-017/.venv-asr')]:
        old_python = ROOT / env_path / 'Scripts/python.exe'
        rebuild = OUT / ('rebuild/' + env_name + '-requirements.txt')
        rebuild.parent.mkdir(parents=True, exist_ok=True)
        if not old_python.exists():continue
        r = subprocess.run([str(old_python), '-B', '-m', 'pip', 'freeze'], capture_output=True, text=True, timeout=90)
        if r.returncode:
            raise RuntimeError('Cannot freeze old environment')
        text = re.sub(r'(https?://)[^/\s@]+:[^/\s@]+@', r'\1[REDACTED]@', r.stdout)
        if SECRET.search(text.encode()):raise RuntimeError('Unexpected credential in dependency lock')
        rebuild.write_text(text, encoding='utf-8')
        rows.append({'path': '_rebuild/sg-retrieval-006-requirements.txt', 'source': str(rebuild),
                     'bytes': rebuild.stat().st_size, 'sha256': hash_file(rebuild)})
    holds = [x for x in excluded if x['reason'].endswith('hold') or 'hold_' in x['reason']]
    data = {'version': 1, 'tag': TAG, 'files': rows, 'excluded': excluded,
            'hold_files': holds, 'archive_file_count': len(rows), 'archive_bytes': sum(x['bytes'] for x in rows),
            'excluded_bytes': sum(x['bytes'] for x in excluded), 'source_modified': False,
            'notes': ['Original root files are read from a sealed snapshot.',
                      'Virtualenv/cache contents are reconstructable; dependency lock is included.',
                      'No raw application sessions or files outside Second_Generation selected.',
                      'Any sensitive hold is not eligible for deletion.']}
    put(OUT / 'inventory.json', data)
    print(json.dumps({'inventory_complete': True, 'files': len(rows), 'bytes': data['archive_bytes'],
                      'excluded_files': len(excluded), 'sensitive_holds': len(holds)}), flush=True)


class Volumes:
    def __init__(self):
        self.n = 0; self.f = None; self.used = 0; self.parts = []
    def write(self, data):
        original = len(data); view = memoryview(data)
        while view:
            if self.f is None or self.used == CHUNK:
                if self.f:self.f.close()
                self.n += 1; self.used = 0
                p = OUT / ('legacy.tar.gz.part%03d' % self.n)
                if p.exists():raise RuntimeError('Partial archive already exists; do not overwrite')
                self.f = p.open('xb'); self.parts.append(p)
            n = min(len(view), CHUNK - self.used)
            self.f.write(view[:n]); self.used += n; view = view[n:]
        return original
    def close(self):
        if self.f:self.f.close();self.f = None
    def flush(self):
        if self.f:self.f.flush()


class CheckedReader:
    def __init__(self, f):self.f = f;self.h = hashlib.sha256()
    def read(self, n=-1):
        b = self.f.read(n);self.h.update(b);return b


def pack():
    if (OUT / 'package.json').exists():
        print('Package already complete; not repacking', flush=True);return
    inv = read(OUT / 'inventory.json')
    inner = {'tag': TAG, 'files': [{k:v for k,v in x.items() if k != 'source'} for x in inv['files']],
             'excluded': inv['excluded'], 'restore': 'Concatenate volumes in name order, then read gzip tar; preserve relative paths. Rebuild the old virtualenv from _rebuild; it is intentionally not included.'}
    raw = (json.dumps(inner, ensure_ascii=False, indent=2) + '\n').encode()
    vols = Volumes()
    try:
        with tarfile.open(fileobj=vols, mode='w|gz', compresslevel=1) as tar:
            ti = tarfile.TarInfo('_archive/MANIFEST.json');ti.size = len(raw);ti.mode = 0o644;ti.mtime = 0
            tar.addfile(ti, io.BytesIO(raw))
            for i, row in enumerate(inv['files']):
                p = Path(row['source'])
                if p.stat().st_size != row['bytes']:raise RuntimeError('Frozen size changed: ' + row['path'])
                ti = tarfile.TarInfo(row['path']);ti.size = row['bytes'];ti.mode = 0o644;ti.mtime = 0
                with p.open('rb') as f:
                    checked = CheckedReader(f);tar.addfile(ti, checked)
                    if checked.h.hexdigest() != row['sha256']:raise RuntimeError('Frozen content changed: ' + row['path'])
                if (i + 1) % 250 == 0:print(json.dumps({'packed': i+1, 'total': len(inv['files'])}), flush=True)
    finally:vols.close()
    parts = [{'name': p.name, 'bytes': p.stat().st_size, 'sha256': hash_file(p)} for p in vols.parts]
    payload = {'tag': TAG, 'repo': REPO, 'source_files': len(inv['files']),
               'source_bytes': inv['archive_bytes'], 'parts': parts, 'manifest_sha256': hashlib.sha256(raw).hexdigest(),
               'inventory_sha256': hash_file(OUT / 'inventory.json'), 'format': 'gzip tar split at 512MiB; concatenate lexicographically'}
    put(OUT / 'package.json', payload)
    print(json.dumps({'package_complete': True, 'volumes': len(parts), 'compressed_bytes': sum(x['bytes'] for x in parts)}), flush=True)


def credential():
    env = os.environ.copy();env.update(GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='Never')
    r = subprocess.run(['git', 'credential', 'fill'], input='protocol=https\nhost=github.com\n\n',
                       capture_output=True, text=True, env=env, timeout=30)
    fields = dict(x.split('=', 1) for x in r.stdout.splitlines() if '=' in x)
    if r.returncode or not fields.get('password'):
        raise RuntimeError('Normal GitHub login required; no credential available. Sources retained.')
    return fields['password']


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new and urllib.parse.urlparse(newurl).hostname not in {'api.github.com', 'github.com'}:
            new.remove_header('Authorization')
        return new


def api(token, path, data=None, method=None):
    req = urllib.request.Request(API + path, data=json.dumps(data).encode() if data is not None else None,
         headers={'Authorization': 'Bearer ' + token, 'User-Agent': 'AITOY-migration',
                  'Accept': 'application/vnd.github+json', 'Content-Type': 'application/json'}, method=method)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=90) as f:return json.load(f)
        except urllib.error.HTTPError as exc:
            if exc.code not in {429, 502, 503, 504} or attempt == 3:raise
            print(json.dumps({'api_retry': attempt+1, 'http_status': exc.code, 'path': path}), flush=True)
        except urllib.error.URLError:
            if attempt == 3:raise
            print(json.dumps({'api_retry': attempt+1, 'reason': 'transient_connection_or_tls_eof', 'path': path}), flush=True)
        time.sleep(min(2**attempt, 5))


def release(token):
    try:return api(token, '/releases/tags/' + TAG)
    except urllib.error.HTTPError as e:
        if e.code != 404:raise
        return None


def publish():
    package = read(OUT / 'package.json');token = credential()
    repo = api(token, '')
    if not repo.get('private') or repo['full_name'] != REPO:raise RuntimeError('Archive destination is not the approved private repository')
    marker = 'Manifest-SHA256: ' + package['manifest_sha256']
    rel = release(token)
    if rel and marker not in (rel.get('body') or ''):raise RuntimeError('Existing release differs; never overwrite')
    if not rel:
        rel = api(token, '/releases', {'tag_name': TAG, 'target_commitish': repo['default_branch'],
             'name': '二代中文产品线历史归档 2026-11-15 v1', 'draft': False, 'prerelease': False,
             'body': '# Second-generation Chinese line archival\n\nRetired, not accepted as product content. English BabyTalk work is separate.\n\n' + marker +
             '\n\nConcatenate legacy.tar.gz.partNNN in order, then read gzip tar. Verify every volume against package.json and every member against _archive/MANIFEST.json. Rebuild environments; no production credentials or app raw sessions included.\n'})
    local = [OUT / x['name'] for x in package['parts']] + [OUT / 'package.json']
    existing = {x['name']: x for x in api(token, '/releases/' + str(rel['id']) + '/assets?per_page=100')}
    receipts = []
    for path in local:
        size = path.stat().st_size;digest = hash_file(path)
        if path.name in existing:
            a = existing[path.name]
            if a['size'] != size:raise RuntimeError('Existing asset size differs')
        else:
            url = rel['upload_url'].split('{',1)[0] + '?name=' + urllib.parse.quote(path.name)
            print(json.dumps({'uploading': path.name, 'bytes': size}), flush=True)
            req = urllib.request.Request(url, data=path.read_bytes(), method='POST', headers={
                'Authorization': 'Bearer ' + token, 'User-Agent': 'AITOY-migration',
                'Content-Type': 'application/octet-stream', 'Content-Length': str(size)})
            with urllib.request.urlopen(req, timeout=1800) as f:a = json.load(f)
        receipts.append({'name': path.name, 'id': a['id'], 'bytes': size, 'sha256': digest,
                         'api_url': a['url'], 'download_url': a['browser_download_url']})
        put(OUT / 'upload-receipt.json', {'tag': TAG, 'repo_private': True, 'release_url': rel['html_url'], 'assets': receipts, 'upload_complete': False})
    put(OUT / 'upload-receipt.json', {'tag': TAG, 'repo_private': True, 'release_url': rel['html_url'], 'assets': receipts, 'upload_complete': True})
    print(json.dumps({'uploaded': len(receipts), 'release_url': rel['html_url']}), flush=True)


class Sequential:
    def __init__(self, paths):self.paths = iter(paths);self.f = None
    def read(self, n=-1):
        if n < 0:n = 1024 * 1024
        result = bytearray()
        while len(result) < n:
            if self.f is None:
                try:self.f = next(self.paths).open('rb')
                except StopIteration:break
            block = self.f.read(n-len(result))
            if block:result.extend(block)
            else:self.f.close();self.f = None
        return bytes(result)
    def close(self):
        if self.f:self.f.close();self.f = None


def verify_remote():
    receipt = read(OUT / 'upload-receipt.json');package = read(OUT / 'package.json')
    if not receipt['upload_complete']:raise RuntimeError('Upload incomplete')
    token = credential();opener = urllib.request.build_opener(SafeRedirect())
    downloads = OUT / 'redownload';downloads.mkdir(exist_ok=True)
    got = {}
    for item in receipt['assets']:
        path = downloads / item['name']
        if not path.exists() or hash_file(path) != item['sha256']:
            req = urllib.request.Request(item['api_url'] + '?download=1', headers={
                'Authorization': 'Bearer ' + token, 'User-Agent': 'AITOY-migration', 'Accept': 'application/octet-stream'})
            h = hashlib.sha256();total = 0
            print(json.dumps({'redownloading': item['name']}), flush=True)
            with opener.open(req, timeout=1800) as response, path.open('wb') as f:
                for b in iter(lambda: response.read(4 * 1024 * 1024), b''):
                    f.write(b);h.update(b);total += len(b)
            if total != item['bytes'] or h.hexdigest() != item['sha256']:
                raise RuntimeError('Remote download mismatch: ' + item['name'])
        got[item['name']] = path
    remote_package = read(got['package.json'])
    if remote_package != package:raise RuntimeError('Remote package manifest differs')
    seq = Sequential([got[x['name']] for x in package['parts']]);seen = set();expected = None;total = 0
    try:
        with tarfile.open(fileobj=seq, mode='r|gz') as tar:
            for member in tar:
                safe_relative(member.name)
                if not member.isfile():raise RuntimeError('Unexpected non-file archive member')
                f = tar.extractfile(member)
                if member.name == '_archive/MANIFEST.json':
                    raw = f.read()
                    if hashlib.sha256(raw).hexdigest() != package['manifest_sha256']:raise RuntimeError('Inner manifest mismatch')
                    expected = {x['path']: x for x in json.loads(raw)['files']};continue
                if expected is None or member.name not in expected or member.name in seen:raise RuntimeError('Unexpected archive path')
                row = expected[member.name];h = hashlib.sha256();n = 0
                for b in iter(lambda: f.read(4*1024*1024), b''):h.update(b);n += len(b)
                if n != row['bytes'] or h.hexdigest() != row['sha256']:raise RuntimeError('Restored member differs: ' + member.name)
                seen.add(member.name);total += n
                if len(seen) % 300 == 0:print(json.dumps({'verified_members': len(seen), 'bytes': total}), flush=True)
    finally:seq.close()
    if set(expected or {}) != seen:raise RuntimeError('Missing restored files')
    put(OUT / 'remote-verification.json', {'tag': TAG, 'release_url': receipt['release_url'], 'verified': True,
        'redownloaded_assets': len(receipt['assets']), 'full_members_verified': len(seen), 'full_bytes_verified': total,
        'sample_only': False, 'source_deleted': False, 'package_sha256': hash_file(OUT / 'package.json'),
        'restore_method': 'Every member fully decompressed and hashed from newly downloaded remote assets; no code executed.'})
    print(json.dumps({'remote_fully_verified': True, 'files': len(seen), 'bytes': total}), flush=True)


def verify_inputs(output):
    inv = read(OUT / 'inventory.json');bad = []
    for x in inv['files']:
        p = Path(x['source'])
        if not p.exists() or p.stat().st_size != x['bytes'] or hash_file(p) != x['sha256']:bad.append(x['path'])
    target = output.resolve()
    allowed = (ROOT / 'harness/en-migration-001').resolve()
    if not target.is_relative_to(allowed):raise RuntimeError('Mechanical output outside authorized directory')
    put(target / 'DONE.json', {'status': 'mechanical_complete' if not bad else 'failed', 'files': len(inv['files']),
        'mismatches': bad, 'source_edited': False, 'algorithm_accepted': False, 'source_deleted': False})
    print(json.dumps({'mechanical_checked': len(inv['files']), 'mismatches': len(bad)}), flush=True)
    if bad:raise RuntimeError('Frozen source mismatch')


if __name__ == '__main__':
    ap = argparse.ArgumentParser();ap.add_argument('action', choices=['inventory','pack','publish','verify-remote','verify-inputs'])
    ap.add_argument('--out', type=Path);args = ap.parse_args();OUT.mkdir(parents=True, exist_ok=True)
    if args.action == 'inventory':inventory()
    elif args.action == 'pack':pack()
    elif args.action == 'publish':publish()
    elif args.action == 'verify-remote':verify_remote()
    elif args.action == 'verify-inputs':
        if not args.out:ap.error('--out required')
        verify_inputs(args.out)
