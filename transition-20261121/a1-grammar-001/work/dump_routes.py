import sys,json,argparse,copy
from pathlib import Path
BASE=Path(r'C:\AITOY_NEW\Second_Generation')
p=argparse.ArgumentParser();p.add_argument('--patched',action='store_true');p.add_argument('--out',required=True)
a=p.parse_args()
if a.patched:
    sys.path.insert(0,str(BASE/'transition-20261121'/'a1-grammar-001'/'work'/'new'/'english'))
sys.path.insert(1 if a.patched else 0,str(BASE/'english'))
from holiday_dialogue import HolidayDialogue
card=str(BASE/'production_library'/'user-test-011')
cases=[
'hello','hi','hey','helo','hallo','hulo','kalo','hello buddy','hello tell me a story',
'what can you do','thank you','thank you buddy','good by','good night','see you','bye bye',
'play christmas music','what is christmas','w christmas','halloween meaning','what is halloween',
'stary w','story two','track one','track eighty one','track aeion','track a tin',
'play hotel california','play honta canifuia','play the fir tree','play fair tree',
'play nightingale','play the little match girl','i am sad','i am happy','one is eight',
'what is a spider','how many legs does a spider have','2 plus 2','stop','goodbye','silence',
'i love you','tell me a joke','are you a robot','i am tired','can you sing'
]
base=HolidayDialogue(card_root=card)
rows=[]
for text in cases:
    d=copy.deepcopy(base)
    r=d.route(text,input_mode='asr_final')
    rows.append({'input':text,'decision':r.get('decision'),'answer_id':r.get('answer_id'),'text':r.get('text'),'action':r.get('action')})
Path(a.out).write_text(json.dumps(rows,ensure_ascii=False,indent=1),encoding='utf8')
print('wrote',a.out,len(rows))
