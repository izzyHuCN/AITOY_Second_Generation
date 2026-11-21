import hashlib,json,os
from pathlib import Path
src=Path(r"C:\AITOY_BACKUPS\SG_20261120_021\second-generation-20261120.tar")
outdir=src.parent/"release"
outdir.mkdir(exist_ok=True)
parts=[];size=src.stat().st_size;chunk=512*1024*1024;h=hashlib.sha256()
with src.open("rb") as f:
    index=1
    while True:
        data=f.read(chunk)
        if not data:break
        h.update(data)
        name=f"second-generation-20261120.tar.part{index:03d}"
        p=outdir/name;p.write_bytes(data)
        parts.append({"name":name,"size":len(data),"sha256":hashlib.sha256(data).hexdigest()})
        print(name,len(data),parts[-1]["sha256"],flush=True)
        index+=1
package={"format":"aitoy-second-generation-backup-v1","created_at":"2026-11-20T11:28:00+08:00","release":"second-generation-20261120-v1","workspace":"C:\\AITOY_NEW\\Second_Generation","release_basis":"EN-MATCH-021","snapshot":"C:\\AITOY_BACKUPS\\SG_20261120_021","tar":{"name":src.name,"size":size,"sha256":h.hexdigest()},"parts":parts,"file_count":25416,"dir_count":2229,"logical_bytes":15018073156,"unique_bytes":4098748318,"hardlinks":7326,"copies":18090,"excluded":["english/output/asr-captures (raw child/family recordings)","selected secret files (3 paths)","venvs/site-packages/__pycache__/node_modules/.git/.dsh-vision-router","symlinks"],"restore":"Extract all parts, concatenate in order, verify tar sha256, then extract tar; restore TREE to a new empty directory."}
(outdir/"package.json").write_text(json.dumps(package,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print("TAR",size,h.hexdigest())
