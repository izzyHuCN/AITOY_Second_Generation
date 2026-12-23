"""Local receipt creation and read-only integrity checks. Run from D0."""
import sys, hashlib, json
from pathlib import Path
p=Path(__file__).resolve().parents[1]
roles='ABCDEFGHI'
def digest(f):
    with f.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def collect(role):
    d=p/role
    if d.is_symlink() or d.resolve().parent!=p:raise ValueError(role)
    files=[d/'REPORT.md']
    for name in ['export','ready','merged']:
        root=d/name
        if root.exists():
            if root.resolve()!=root or root.is_symlink():raise ValueError(root)
            files.extend(sorted(f for f in root.rglob('*') if f.is_file()))
    result={}
    for f in files:
        if f.is_symlink() or f.resolve()!=f or not f.is_file():raise ValueError(f)
        result[f.relative_to(d).as_posix()]=digest(f)
    return result
def main():
    if sys.argv[1:]==['check']:
        for r in roles:
            try:
                v=json.loads((p/r/'DONE.json').read_text('utf-8-sig'))
                ok=v['role']==r and v['batch']=='093' and collect(r)==v['sha256']
                print(r,v['status'],'HASH_OK' if ok else 'HASH_FAIL',len(v['sha256']))
            except FileNotFoundError:print(r,'MISSING')
            except Exception as e:print(r,'INVALID',str(e))
        return
    r,status=sys.argv[1:]
    if r not in list(roles) or status not in ('ready','partial','blocked'):raise ValueError()
    t=p/r/'DONE.json'
    h=collect(r)
    if status=='ready' and len(h)<2:raise ValueError('Need at least one artifact in export, ready or merged')
    if t.exists() and json.loads(t.read_text('utf-8-sig'))['status']=='ready':raise ValueError('frozen')
    temp=t.with_suffix('.tmp')
    with temp.open('x',encoding='utf8')as f:json.dump(dict(batch='093',role=r,status=status,sha256=h),f,ensure_ascii=False,indent=2)
    temp.replace(t)
    print(r,status,len(h))
if __name__=='__main__':main()
