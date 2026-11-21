
import os,json,re
root=r"C:\AITOY_NEW\Second_Generation"
rows=[]
for dp,dns,fns in os.walk(root):
    rel=os.path.relpath(dp,root)
    for f in fns:
        p=os.path.join(dp,f)
        try: s=os.path.getsize(p)
        except OSError: continue
        rows.append((rel.replace("\\","/"),s))
allb=sum(s for _,s in rows)
pats={
 "isolated":r"(^|/)isolated-(owner|runtime)(/|$)",
 "asr-captures":r"(^|/)asr-captures(/|$)",
 "venv":r"(^|/)\.venv(/|$)",
 "pycache":r"(^|/)__pycache__(/|$)",
 "downloads":r"(^|/)downloads(/|$)",
 "node_modules":r"(^|/)node_modules(/|$)",
 "dsh-vision":r"(^|/)\.dsh-vision-router(/|$)",
 "harness":r"^harness/",
}
for k,pat in pats.items():
    rx=re.compile(pat)
    sel=[s for r,s in rows if rx.search(r)]
    print(f"{k}: {sum(sel)/2**30:.2f} GiB files={len(sel)}")
def keep(r):
    return not any(re.search(p,r) for p in [pats['isolated'],pats['asr-captures'],pats['venv'],pats['pycache'],pats['downloads'],pats['node_modules'],pats['dsh-vision']])
kb=sum(s for r,s in rows if keep(r))
print(f"all {allb/2**30:.2f} GiB; curated {kb/2**30:.2f} GiB; files {len(rows)}")
