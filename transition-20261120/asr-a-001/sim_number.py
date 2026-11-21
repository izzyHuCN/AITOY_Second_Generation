import difflib,re,sys
sys.path.insert(0,r"C:\AITOY_NEW\Second_Generation\english")
from media_names import CARDINALS,TENS
from hotword_spot import number_word
for body in ["aeion","a tin","eeen","w","to","too"]:
 left=re.sub(r"[^a-z]","",body)
 rows=[]
 for n in range(1,100):
  right=re.sub(r"[^a-z]","",number_word(n));ratio=difflib.SequenceMatcher(None,left,right).ratio();rows.append((ratio,n,number_word(n)))
 rows.sort(reverse=True);print(body,rows[:5])
