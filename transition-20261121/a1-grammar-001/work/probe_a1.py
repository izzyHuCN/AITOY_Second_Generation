import sys, json
from pathlib import Path
BASE=Path(r'C:\AITOY_NEW\Second_Generation')
PATCHED=BASE/'transition-20261121'/'a1-grammar-001'/'work'/'new'/'english'
ORIG=BASE/'english'
sys.path.insert(0,str(PATCHED));sys.path.insert(1,str(ORIG))
import holiday_dialogue, media_names, hotword_spot
print('holiday_dialogue file',holiday_dialogue.__file__)
card=BASE/'production_library'/'user-test-011'
d=holiday_dialogue.HolidayDialogue(card_root=str(card))
cases=['hello','hiya','howdy','thank you','thank you buddy','what can you do','i love you','tell me a joke','good night','see you','bye bye','w christmas','what is christmas','one is eight','play hotel california','hello tell me a story','can you sing','i am tired','are you a robot']
for t in cases:
    r=d.route(t,input_mode='asr_final')
    print(t,'=>',r.get('decision'),'|',r.get('answer_id'),'|',str(r.get('text'))[:80])
print('word_number 240',media_names._word_number('two hundred forty'))
print('word_number 999',media_names._word_number('nine hundred ninety nine'))
print('word_number 1000',media_names._word_number('one thousand'))
print('number_word 240',hotword_spot.number_word(240))
print('number_word 1000',hotword_spot.number_word(1000))
# bounded title prefilter: 1000 entries, 100 text-plausible, only 48 acoustic calls
class Dummy:
    def __init__(self):
        self.entries=[]
        self.by_id={}
        for i in range(1,1001):
            e={'kind':'story','id':f'S{i:03d}','call_name':'story number '+str(i),'aliases':['story number '+str(i)]}
            self.entries.append(e);self.by_id[('story',e['id'])]=e
dummy=Dummy()
calls=[]
def score_phrase(text):
    calls.append(text)
    return (-1.0,0,100)
# make many entries text-similar to 'story number one'
for e in dummy.entries: e['aliases']=['story number one']
# order not used for title path
res=hotword_spot.propose(dummy,{'story':[],'music':[]},'play story number one','play story number one',score_phrase,120)
print('title prefilter calls',len(calls),'result',res.get('identity') if res else None)
print('calls <= 49',len(calls)<=49)
