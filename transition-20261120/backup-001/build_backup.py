
import os,sys,hashlib,shutil,json,time,re,stat
from pathlib import Path
ROOT=Path(r"C:\AITOY_NEW\Second_Generation")
OUT=Path(r"C:\AITOY_BACKUPS\SG_20261120_021")
STAGE=OUT/"stage"; TREE=STAGE/"TREE"
SKIP_DIR=re.compile(r"(^|/)(\.venv|__pycache__|node_modules|\.git|\.dsh-vision-router|asr-captures|site-packages|[^/]+-venv)(/|$)")
SKIP_FILE=re.compile(r"(^|/)(secrets?\.ya?ml|\.env(\..*)?|credentials?\.json|auth\.json|tokens?\.json|id_rsa.*|.*secret.*|.*\.(p12|pfx))$",re.I)
SKIP_EXT={".pyc",".pyo"}
def rel(p): return p.relative_to(ROOT).as_posix()
def sha(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for b in iter(lambda:f.read(4*1024*1024),b""): h.update(b)
    return h.hexdigest()
def main():
    if STAGE.exists():
        print("stage exists, refusing",file=sys.stderr); return 2
    TREE.mkdir(parents=True)
    rows=[]; dirs=[]; skipped=[]; seen_hash={}; seen_inode={}; content_bytes=0; logical=0; links=0; copies=0
    t0=time.time()
    for dp,dns,fns in os.walk(ROOT):
        dns[:]=sorted(d for d in dns if not SKIP_DIR.search((Path(dp)/d).relative_to(ROOT).as_posix()))
        rel_dir=Path(dp).relative_to(ROOT).as_posix()
        if rel_dir!="." and not any((Path(dp)/x).exists() for x in []):
            pass
        if rel_dir!=".": dirs.append(rel_dir)
        for fn in sorted(fns):
            src=Path(dp)/fn; r=rel(src)
            if SKIP_FILE.search(r) or src.suffix.lower() in SKIP_EXT:
                skipped.append((r,"secret/cache")); continue
            if src.is_symlink():
                skipped.append((r,"symlink")); continue
            try: st=src.stat()
            except OSError as e:
                skipped.append((r,f"stat:{e}")); continue
            logical+=st.st_size
            dst=TREE/r
            dst.parent.mkdir(parents=True,exist_ok=True)
            key=(st.st_dev,st.st_ino)
            if key in seen_inode:
                h,first=seen_inode[key]
                try: os.link(first,dst); links+=1
                except OSError: shutil.copy2(src,dst); copies+=1
                rows.append((r,st.st_size,h,"hardlink")); continue
            h=sha(src)
            if h in seen_hash:
                first=seen_hash[h]
                try: os.link(first,dst); links+=1
                except OSError: shutil.copy2(src,dst); copies+=1
                rows.append((r,st.st_size,h,"hardlink")); seen_inode[key]=(h,first); continue
            shutil.copy2(src,dst); copies+=1
            seen_hash[h]=dst; seen_inode[key]=(h,dst); content_bytes+=st.st_size
            rows.append((r,st.st_size,h,"copy"))
            if len(rows)%2000==0: print("scanned",len(rows),round(logical/2**30,2),"GiB",flush=True)
    rows.sort(); dirs.sort()
    with open(STAGE/"MANIFEST.tsv","w",encoding="utf-8",newline="\n") as f:
        f.write("path\tsize\tsha256\tstorage\n")
        for r,s,h,k in rows: f.write(f"{r}\t{s}\t{h}\t{k}\n")
    (STAGE/"DIRS.txt").write_text("\n".join(dirs)+("\n" if dirs else ""),encoding="utf-8")
    (STAGE/"EXCLUSIONS.txt").write_text("\n".join(f"{r}\t{why}" for r,why in skipped)+("\n" if skipped else ""),encoding="utf-8")
    restore=f"""# Second Generation backup 2026-11-20 (EN-MATCH-021)

This archive is a path-complete snapshot of C:\\AITOY_NEW\\Second_Generation at 2026-11-20 before EN-MATCH-022.
It is content-deduplicated: duplicate files are hard links inside TREE; every original path is present.

- Files: {len(rows)}
- Directories: {len(dirs)}
- Logical size: {logical} bytes ({logical/2**30:.3f} GiB)
- Unique content stored: {content_bytes} bytes ({content_bytes/2**30:.3f} GiB)
- Hard links: {links}; full copies: {copies}
- Excluded: {len(skipped)} entries (raw ASR captures, .venv/site-packages, __pycache__, secrets, symlinks). See EXCLUSIONS.txt.
- Manifest: MANIFEST.tsv (path, size, sha256, storage)

Restore (Windows, from the extracted folder):
1. Verify every MANIFEST.tsv row against TREE\\<path>; files marked hardlink share content and still exist at their own path.
2. Copy TREE\\* back to a NEW empty directory, not over a live project.
3. Do not run two restores into the same directory.

This snapshot is a rollback reference. It does not authorize modifying frozen EN-MATCH-018..021 files.
"""
    (STAGE/"RESTORE.md").write_text(restore,encoding="utf-8")
    print(json.dumps({"files":len(rows),"dirs":len(dirs),"logical":logical,"content":content_bytes,"links":links,"copies":copies,"excluded":len(skipped),"seconds":round(time.time()-t0,1)},ensure_ascii=False))
    return 0
if __name__=="__main__": sys.exit(main())
