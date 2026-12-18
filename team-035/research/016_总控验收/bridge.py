from pathlib import Path as P
import json,sys,collections
q=P(__file__).resolve().parent
d=q.parent/'016'
sys.path.insert(0,str(d/'Harness-D/replay'))
from state_machine.core import DialogMachine
assert (d/'Harness-D/replay') in P(sys.modules['state_machine.core'].__file__).resolve().parents
with (q/'bridge.jsonl').open('w',encoding='utf8') as f:
 for p in (d/'Harness-C/events').glob('EVENTS_016*.jsonl'):
  c=collections.Counter()
  for e in map(json.loads,p.open(encoding='utf8')):
   t=e['target']
   dec=dict(action=e['action'],target_text=t['text'],target_intent=t['intent'],target_v_id=t['v_id'],score=e['confidence']['score'],ambiguous=e['confidence']['ambiguous'],reason=e['evidence']['reason'],reply=e['reply'],requires_user_confirm=e['requires_user_confirm'])
   m=DialogMachine()
   r=m.observe(dict(type='match',decision=dec))
   c[e['action'],r.action,r.state,r.reply==e['reply'],bool(r.media)]+=1
   print(json.dumps([p.name,e['turn_id'],e['action'],r.action,r.state,r.reply,bool(r.media)]),file=f)
  print(p.name,c)
