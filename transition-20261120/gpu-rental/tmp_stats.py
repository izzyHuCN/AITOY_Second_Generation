import json,collections,statistics
p=r"C:\AITOY_NEW\Second_Generation\transition-20261120\asr-a-002\train_adapter\field\manifest.jsonl"
rows=[json.loads(l) for l in open(p,encoding="utf-8") if l.strip()]
test=[r for r in rows if r.get("split")=="test" and not r.get("exclude")]
print("n",len(test))
lens=[len(r["ref"].split()) for r in test]
print("words min/med/mean/max",min(lens),statistics.median(lens),round(statistics.mean(lens),2),max(lens))
print("by_len",dict(collections.Counter(lens)))
print("vocab",collections.Counter(w for r in test for w in r["ref"].split()).most_common(30))
print("ages",dict(collections.Counter(r.get("age") for r in test)))
