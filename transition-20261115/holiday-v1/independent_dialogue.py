"""Independent natural paraphrases and state checks; body evidence retained."""
import json
from pathlib import Path
import random
import sys
from review_paths import output_dir

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'english'))
from holiday_dialogue import HolidayDialogue


def main():
    out = output_dir(Path(__file__).parent)
    cases = []
    def run(name, utterances, judge):
        d = HolidayDialogue(rng=random.Random(218))
        rows = []
        for i, text in enumerate(utterances):
            result = d.route(text,now=i+1)
            rows.append({'input':text, **{k:v for k,v in result.items() if k!='segments'}})
        cases.append({'name':name,'pass':bool(judge(rows)),'turns':rows})

    run('christmas_polite_date', ['Can you tell me when Christmas is?'], lambda r:'December 25' in r[-1]['text'])
    run('halloween_date_paraphrase', ['When do people celebrate Halloween?'], lambda r:'October 31' in r[-1]['text'])
    run('date_pronoun_after_topic', ['Tell me about Halloween','What date is it on?'], lambda r:'October 31' in r[-1]['text'])
    run('four_turn_body_fit', ['What is Christmas?','When is it?','What do people usually do?','Does everyone celebrate it?'], lambda r:'December 25' in r[1]['text'] and any(w in r[2]['text'].lower() for w in ('food','gift','music')) and 'not everyone' in r[3]['text'].lower())
    run('explicit_topic_switch', ['What is Halloween?','What about Christmas?','When is it?'], lambda r:'December 25' in r[-1]['text'] and 'October 31' not in r[-1]['text'])
    run('polite_generic_story', ['Please tell me a story.'], lambda r:r[-1]['action']=='story')
    run('could_read_generic_story', ['Could you read me a story?'], lambda r:r[-1]['action']=='story')
    run('hear_named_story', ['Can I hear The Blue Scarf?'], lambda r:r[-1].get('story_id')=='blue_scarf')
    run('would_like_named_story', ['I would like to hear The Blue Scarf.'], lambda r:r[-1].get('story_id')=='blue_scarf')
    run('standalone_title', ['The Blue Scarf'], lambda r:r[-1].get('story_id')=='blue_scarf')
    run('quoted_title_request', ['Please read "The Blue Scarf".'], lambda r:r[-1].get('story_id')=='blue_scarf')
    run('thank_you_retains_story', ['Tell me The Blue Scarf story','Thank you','Another one, please.'], lambda r:r[-1]['action']=='story' and r[-1].get('story_id')!='blue_scarf')
    run('compliment_retains_story', ['Tell me The Blue Scarf story','You are amazing','Another story please'], lambda r:r[-1]['action']=='story' and r[-1].get('story_id')!='blue_scarf')
    run('negated_story_not_executed', ['Do not read The Blue Scarf.'], lambda r:r[-1]['action']!='story')
    run('reported_stop_not_executed', ['My teacher said stop.'], lambda r:r[-1]['action'] not in ('stop','goodbye'))
    run('explicit_goodbye', ['What is Christmas?','Goodbye'], lambda r:r[-1]['action']=='goodbye')
    run('unknown_title_not_forced', ['Please read The Glass Elephant story'], lambda r:r[-1]['action']!='story')
    run('unknown_choice_second', ['Please read The Glass Elephant story','The second one'], lambda r:r[-1]['action']=='story')
    run('new_math_outranks_story', ['Tell me The Blue Scarf story','What is two times sixteen?'], lambda r:r[-1]['action']=='speak' and '32' in r[-1]['text'])
    d = HolidayDialogue(rng=random.Random(330))
    replies = [d.route('Explain quantum field theory',now=i+1) for i in range(4)]
    cases.append({'name':'fallback_varies_without_state_action_change',
                  'pass':len(set(r['text'] for r in replies))>=3 and all(r['action']=='speak' for r in replies),
                  'turns':[{k:v for k,v in r.items() if k!='segments'} for r in replies]})
    report = {'kind':'independent_text_body_and_state_review','cases':cases,
              'passed':sum(c['pass'] for c in cases),'total':len(cases),
              'ASR_tested':False,'audio_played':False,'child_experience_accepted':False}
    (out/'independent-dialogue.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'passed':report['passed'],'total':report['total'], 'failed':[c['name'] for c in cases if not c['pass']]},ensure_ascii=False))
    return 0 if all(c['pass'] for c in cases) else 1


if __name__ == '__main__':
    raise SystemExit(main())
