import hashlib,json,os
from pathlib import Path
ROOT=Path(r"C:\AITOY_NEW\Second_Generation")
OUT=ROOT/"transition-20261120/cleanup-001/deleted-20261120"
OUT.mkdir(parents=True,exist_ok=True)
transition=ROOT/"transition-20261117"
runtime_reports=["en-holiday-freeze-check-001","en-holiday-final-check-002","en-holiday-frozen-check-003"]
roots=[("transition-20261117",transition)]
for name in runtime_reports:
    roots.append((f"english/reports/{name}/independence/isolated-runtime",ROOT/"english/reports"/name/"independence/isolated-runtime"))
def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()
rows=[]; summary=[]
for label,root in roots:
    files=[]; total=0
    for p in sorted(root.rglob("*")):
        if p.is_file() and not p.is_symlink():
            n=p.stat().st_size; files.append((p,n,sha(p))); total+=n
    summary.append({"label":label,"path":str(root),"files":len(files),"bytes":total,"mb":round(total/1048576,2)})
    for p,n,h in files:
        rows.append((label,str(p.relative_to(root)).replace("\\","/"),n,h))
    if label.startswith("english/reports/"):
        # runtime comparison map
        pass
with (OUT/"DELETED_MANIFEST.tsv").open("w",encoding="utf-8",newline="") as f:
    f.write("root\trelative_path\tbytes\tsha256\n")
    for r in rows: f.write("\t".join(map(str,r))+"\n")
# compare runtimes by relative path + hash
maps={}
for label,root in roots[1:]:
    maps[label]={rel:(n,h) for lab,rel,n,h in rows if lab==label}
base_label=next(iter(maps)); base=maps[base_label]
comp={}
for label,m in maps.items():
    comp[label]={"files":len(m),"identical_to":base_label,"diff":[]}
    if m!=base:
        for k in sorted(set(m)|set(base)):
            if m.get(k)!=base.get(k): comp[label]["diff"].append(k)
(OUT/"DUPLICATE_RUNTIME_COMPARISON.json").write_text(json.dumps({"summary":summary,"comparison":comp},indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
print(json.dumps({"summary":summary,"comparison":comp},indent=2,ensure_ascii=False))
print("output",OUT)