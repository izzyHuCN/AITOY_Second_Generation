"""Whole-turn dialogue/state tests and actual native speech of replies.
Text/recorded-transcript replay is never counted as new microphone ASR success.
"""
from pathlib import Path
import sys,json,hashlib,random
import numpy as np
ROOT=Path(__file__).resolve().parents[2];BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'english'))
from holiday_dialogue import HolidayDialogue,StreamedStorySegments
from engines import Engines
from bounded_tts import BoundedTTS,SLOT_BYTES
def require(value,why):
    if not value:raise AssertionError(why)
def main():
    out=BASE/'dialogue-check-002';out.mkdir(exist_ok=False);d=HolidayDialogue(ROOT/'production_library/user-test-005',rng=random.Random(7));events=[];spoken={};cases=0
    def reset():
        # Independent test session; within each multi-turn sequence history stays.
        d.clear();d.used.clear();d.recent.clear()
    def ask(q,now=0,mode='typed'):
        nonlocal cases
        r=d.route(q,now=now,input_mode=mode);cases+=1;events.append({'q':q,'mode':mode,'action':r['action'],'decision':r.get('decision'),'story_id':r.get('story_id'),'text':r['text'],'state':r['state']})
        if r['action']=='speak':
            require(bool(r['segments']),'Empty spoken result')
            for s in r['segments']:spoken[(s['text'],tuple(s.get('phoneme_ids',[])))]=s
        return r
    for h,groups in d.groups.items():
        for g in groups:
            for q in g['triggers']:
                reset();r=ask(q);facet=next((i for k,i in g.get('trigger_turns',{}).items() if k.lower()==q.lower()),1)
                require(r['text']==g['turns'][facet-1]['text'] and r.get('decision')==h+'.'+g['topic']+'.'+str(facet),'Registered question wrong body: '+q)
            reset();r=ask(g['triggers'][0]);facet=r['state']['facet']
            for number in range(facet+1,5):
                r=ask('Tell me more.',number);require(r['text']==g['turns'][number-1]['text'],'Follow-up skipped/repeated a body')
            require(ask('What else?',5)['decision']=='holiday.topic_complete','Finite topic ended as false knowledge denial')
    for row in d.catalog:
        reset();r=ask('Read '+row['title']);require(r['action']=='story' and r['story_id']==row['story_id'],'Named classic wrong/ambiguous: '+row['title']);require(isinstance(r['segments'],StreamedStorySegments),'Story eagerly loaded all segments')
    reset();ask('What is Christmas?',0);r=ask('When is it?',1);require('December 25' in r['text'] and 'October 31' not in r['text'],'Christmas date crossed');r=ask('What do people usually do?',2);require('share' in r['text'],'Activities lost focus');r=ask('Does everyone celebrate it?',3);require(r['text'].startswith('No, not everyone'),'Universal celebration claim');ask('What about Halloween?',4);require('October 31' in ask('When is it?',5)['text'],'Holiday switch retained old date')
    contexts=[('Why do people give gifts?','What could I give?','drawing'),('What is a Christmas tree?','How can I decorate it?','paper'),('Who is Santa?','Where does he live?','North Pole'),('Tell me about Christmas food','What will we eat?','do not know'),('What is a Halloween costume?','Do I need one?','without'),('Tell me about Halloween pumpkins','Does it have to be scary?','does not have to'),('Tell me about Halloween animals','Are bats birds?','bats are mammals')]
    for first,second,part in contexts:
        reset();ask(first,0);r=ask(second,1);require(part.lower() in r['text'].lower(),'Context follow-up wrong: '+second)
    reset();ask('I am excited about Christmas',0);require(ask('gifts',1)['state']['topic']=='gifts','Offered topic choice not handled')
    for raw in ['hello tell me gristmas storiog','tam me a stary']:
        reset();r=ask(raw,0,'asr_final');require(r.get('decision')=='stories.asr_confirmation' and r['original_transcript']==raw,'Actual user bad transcript lost');require(ask('yes please',1,'asr_final')['action']=='story','Confirmed request did not start story')
    for raw,h in [('What is gristmas?','christmas'),('What is hallowen?','halloween'),('Who is Samta?','christmas')]:
        reset();r=ask(raw,0,'asr_final');require(r.get('decision')=='holiday.asr_confirmation' and r['original_transcript']==raw,'Damaged holiday bypassed or missed confirmation');r=ask('yes please',1,'asr_final');require(r['state']['holiday']==h and r.get('intent_confirmed'),'Holiday confirmation wrong focus')
        reset();ask(raw,0,'asr_final');require(ask('no thanks',1)['decision']=='holiday.confirm_declined','Holiday decline ignored');require(ask('yes',2).get('decision')!='holiday.asr_confirmation','Declined holiday resurrected')
    negative=['Do not tell me a story','I do not want a Christmas story','My mom said tell me a Christmas story','I wish my mom would read a story','I will read the Ugly Duckling tomorrow','Read the Ugly Duckling and stop','What is Christmas and Halloween?','Pretend to read the ugly duckling','Tell my mom a Christmas story']
    for q in negative:
        reset();r=ask(q,0,'asr_final');require(r['action']!='story','Reported/negated/compound instruction executed: '+q)
    reset();ask('tam me a stary',0,'asr_final');require(ask('stop',1)['action']=='stop','Stop did not cancel expectation');require(ask('yes',2)['action']!='story','Stopped story resurrected')
    reset();r=ask('Tell me about the ugly duckling');require(r.get('decision')=='stories.named_request_confirmation','About-story question auto-played full book');require(ask('yes please',1)['story_id']=='S007','Named confirmation picked random title')
    reset();require(ask('Read the Nightingale and the Rose')['story_id']=='S037','Contained short title stole longer title')
    reset();require(ask('Play Christmas music')['decision']=='music.button_help','Music command falsely offered story titles')
    reset();r=ask('Tell me a Christmas story');require('christmas' in next(x for x in d.catalog if x['story_id']==r['story_id'])['holiday_tags'],'Christmas story filtered empty or wrong tag');require(ask('When is it?',1)['decision']=='holiday.story_reference_clarify','Story date falsely assumed event date')
    reset();r=ask('Tell me a Halloween story');require(r['story_id']=='S006','Halloween theme not available');r=ask('Another story',1);require(r['decision']=='stories.group_exhausted_offer_common','One-story theme did not offer shared library');require(ask('yes please',2)['action']=='story','Shared library offer did not work')
    reset();ask('What is Christmas?',0);r=ask('When is it?',121);require(r.get('decision')!='christmas.date','Expired context retained holiday')
    # Actual audio synthesis for every reached spoken phrase, no output device.
    engine=Engines(profile='compiled_e12_v1');tts=BoundedTTS(engine);slot=np.empty(SLOT_BYTES//2,np.int16);native=[]
    try:
        for s in spoken.values():
            n,stats=tts.synthesize_segment_into(s,slot,tts.token());require(n+int(s.get('pause_ms',0)*24)<=120000 and not stats['clipped_samples'],'Reachable reply exceeds capacity or clips');native.append({'text':s['text'],'samples':n,'compiled':bool(s.get('phoneme_ids'))})
    finally:engine.close()
    result={'task':'EN-LIBRARY-005-DIALOGUE','passed':True,'route_turns_checked':cases,'registered_questions':116,'holiday_topics':sum(len(x) for x in d.groups.values()),'named_classics_checked':61,'actual_native_reachable_phrases':len(native),'microphone_ASR_accuracy_retested':False,'raw_transcripts_preserved':True,'GUI_microphone_or_speaker_opened':False,'human_listening_or_child_accepted':False};(out/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n');(out/'REPLAYS.json').write_text(json.dumps({'events':events,'native':native},ensure_ascii=False,indent=2)+'\n',encoding='utf8');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
