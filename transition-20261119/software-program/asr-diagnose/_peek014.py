import json,collections
d=json.load(open(r"C:\AITOY_NEW\Second_Generation\transition-20261118\en-asr-014\confirmation-experiment-001\RESULT.json",encoding="utf-8"))
rows=d["results"]
print("keys:", list(rows[0].keys()))
c=collections.Counter(r["kind"] for r in rows); print(c)
for r in rows:
    print(f'{r["kind"][:10]:<10} raw={str(r.get("raw"))[:34]:<34} ref={str(r.get("reference"))[:26]:<26} exp={str(r.get("expected"))[:16]:<16} base={r.get("baseline")} dec={r.get("action_decision")}')
