import json
p = r"C:\AITOY_NEW\Second_Generation\production_library\user-test-011\christmas\dialogue.json"
d = json.load(open(p, encoding="utf-8"))
for g in d["groups"]:
    print(g["topic"], "->", g.get("triggers"))
