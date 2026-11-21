
import os,hashlib,json,collections,time
root=r"C:\AITOY_NEW\Second_Generation"
skip_dirs={".venv","__pycache__","node_modules",".git",".dsh-vision-router"}
files=[]
for dp,dns,fns in os.walk(root):
    dns[:]=[d for d in dns if d not in skip_dirs]
    for f in fns:
        p=os.path.join(dp,f)
        try: st=os.stat(p)
        except OSError: continue
        files.append((p,st.st_size,st.st_ino,st.st_dev))
# unique by inode (hardlinks)
ino={}
for p,s,i,d in files:
    ino[(d,i)]=s
print("logical",sum(s for _,s,_,_ in files)/2**30,"unique-inode",sum(ino.values())/2**30,"files",len(files),"inodes",len(ino))
# hash files >= 1 MiB, group by size
by=collections.defaultdict(list)
for p,s,i,d in files:
    if s>=1024*1024: by[s].append(p)
groups=[]
for s,ps in by.items():
    if len(ps)<2: continue
    hs=collections.defaultdict(list)
    for p in ps:
        h=hashlib.sha256()
        with open(p,"rb") as fh:
            for chunk in iter(lambda: fh.read(1024*1024), b""): h.update(chunk)
        hs[h.hexdigest()].append(p)
    for h,paths in hs.items():
        if len(paths)>1: groups.append((len(paths),s,h,paths))
groups.sort(key=lambda x:x[1]*(x[0]-1),reverse=True)
waste=sum(s*(n-1) for n,s,h,ps in groups)
print("dup groups",len(groups),"waste GiB",waste/2**30)
for n,s,h,ps in groups[:15]:
    print(f"{n}x {s/2**20:.1f} MiB waste {(n-1)*s/2**30:.3f} GiB {h[:12]} {ps[0]}")
json.dump([{"n":n,"size":s,"sha256":h,"paths":ps} for n,s,h,ps in groups],open(os.path.join(root,"transition-20261120","backup-001","duplicates.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
