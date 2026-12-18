"""Shadow, K32 only. No reference field, no playback, no tuning on test labels."""
import math
def pick(ranked,previous=None):
 # ranked contains (candidate, intent, parent, score-per-char) sorted descending
 t,first,parent,score=ranked[0]
 rival=next((p for p in ranked[1:] if p[1]!=first),None)
 diff=score-rival[3] if rival else 0.
 return t,first,parent,diff
def decide(ranked,spf,regret,action,previous=None,control=False):
 if control:return 'control_check'
 if not all(math.isfinite(v) for v in [spf,regret]) or len(ranked)<3:return 'retry'
 t,first,parent,gap=pick(ranked,previous)
 if action=='neutral_check':return 'neutral_check'
 if spf<-.90 or regret>1.8:return 'retry'
 if parent and parent!=previous and ranked[1][1]!=first:
  return 'ask_topic' if action=='confirm' else 'retry'
 if action=='confirm':return 'confirm'
 if action!='retry':return 'retry'
 # Original safeguards on personal emotion and unresolved context remain.
 if first.startswith('EM-') or (parent and previous!=parent):return 'retry'
 if ranked[1][1]==first and gap>=.40 and regret<=1.5:return 'confirm'
 return 'retry'
