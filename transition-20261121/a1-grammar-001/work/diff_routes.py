import json
from pathlib import Path
p=Path(r'C:\AITOY_NEW\Second_Generation\transition-20261121\a1-grammar-001\work')
a=json.loads((p/'routes_original.json').read_text(encoding='utf8'))
b=json.loads((p/'routes_patched.json').read_text(encoding='utf8'))
for x,y in zip(a,b):
    if (x['decision'],x['answer_id'],x['text'],x['action'])!=(y['decision'],y['answer_id'],y['text'],y['action']):
        print('CHANGED',x['input'])
        print('  old',x['decision'],x['answer_id'],repr(x['text'])[:150],x['action'])
        print('  new',y['decision'],y['answer_id'],repr(y['text'])[:150],y['action'])
