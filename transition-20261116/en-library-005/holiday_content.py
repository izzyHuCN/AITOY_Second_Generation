"""Finite holiday conversations, source facts and explicit non-personal replies."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[2];BASE=Path(__file__).resolve().parent
def group(topic,triggers,turns):return {'topic':topic,'triggers':triggers,'turns':[{'turn':i+1,'text':x} for i,x in enumerate(turns)]}
def main():
    out=BASE/'holiday-content';out.mkdir(exist_ok=True)
    ch=json.loads((ROOT/'english/tf-card/christmas/dialogue.json').read_text());ha=json.loads((ROOT/'english/tf-card/halloween/dialogue.json').read_text())
    for d in [ch,ha]:
        for g in d['groups']:
            for t in g['turns']:t.pop('segments',None)
    aliases={
      'christmas':{
       'meaning':['What is Christmas about?','What does Christmas mean?','Why do people celebrate Christmas?','Explain Christmas'],
       'tree':['What is a Christmas tree?','Why do we decorate Christmas trees?','What about Christmas trees?','How do people decorate Christmas trees?'],
       'gifts':['What can I give for Christmas?','What is a Christmas gift?','What about Christmas presents?','Do presents have to cost money?'],
       'santa':['Who is Santa Claus?','What is Santa?','What about Santa?','Is Santa real?','Where does Santa live?'],
       'kindness':['What can I do to help at Christmas?','How can I help at Christmas?'],
       'music':['What music do people play at Christmas?','What about Christmas music?','Why do people sing at Christmas?']},
      'halloween':{
       'meaning':['What is Halloween about?','What does Halloween mean?','Why do people celebrate Halloween?','Explain Halloween'],
       'costume':['What should I wear for Halloween?','What can I dress up as?','What about Halloween costumes?','Do I need a Halloween costume?'],
       'pumpkin':['What is a jack o lantern?','What is a jack-o-lantern?','How can I decorate a pumpkin?','What about pumpkins?'],
       'treats':['What does trick or treat mean?','How do people go trick or treating?','Why do children say trick or treat?','What do people eat at Halloween?','What about Halloween candy?'],
       'feelings':['I am scared of Halloween','I am afraid of Halloween','Halloween makes me scared','I am scared of ghosts'],
       'animals':['What animals are in Halloween stories?','What about Halloween bats?','Are bats birds?']}}
    for d in [ch,ha]:
        for g in d['groups']:g['triggers']+=aliases[d['holiday']].get(g['topic'],[])
    cg={x['topic']:x for x in ch['groups']};hg={x['topic']:x for x in ha['groups']}
    cg['santa']['turns'][0]['text']='Santa is a character in Christmas stories. Different families tell those stories in different ways.'
    cg['santa']['turns'][1]['text']='In many stories, Santa lives at the North Pole. That is a setting in a story, not a place I can visit.'
    cg['music']['turns'][2]['text']='The music button plays the tracks on this card. Pressing it leaves conversation mode.'
    hg['animals']['turns'][3]['text']='We can enjoy animals in stories and learn about real animals too. Real animals are not decorations or toys.'
    cg['santa']['trigger_turns']={'Where does Santa live?':2,'Is Santa real?':3}
    cg['gifts']['trigger_turns']={'What can I give for Christmas?':2}
    cg['tree']['trigger_turns']={'How do people decorate Christmas trees?':2}
    hg['costume']['trigger_turns']={'Do I need a Halloween costume?':4}
    hg['animals']['trigger_turns']={'Are bats birds?':2}
    for q in ['What do people eat at Halloween?','What about Halloween candy?']:hg['treats']['triggers'].remove(q)
    ch['groups'] += [
      group('food',['What do people eat at Christmas?','Tell me about Christmas food','What about Christmas food?','What is Christmas dinner?'],[
       'Some families share a special meal at Christmas. The food depends on the family and where they live.',
       'There is no single meal that everyone eats. You could ask your family about a food they enjoy.',
       'I do not know what your family will eat. A grown up at home can help you find out.',
       'Helping set the table can be one way to join in. Ask what help would be useful.']),
      group('activities',['What do people do at Christmas?','How do people celebrate Christmas?','What can I do for Christmas?','Tell me some Christmas activities'],[
       'Some people decorate, listen to music, share food, or spend time together. Families can choose different activities.',
       'You could draw a card or make a paper decoration. Ask your grown up before using tools.',
       'A quiet story can be an activity too. You do not have to enjoy a noisy celebration.',
       'Not everyone celebrates Christmas. You can be kind and respectful of different choices.']),
      group('greeting',['Merry Christmas','Happy Christmas','I wish you a Merry Christmas','I wish you Merry Christmas','Wishing you a Merry Christmas','How do I say Merry Christmas?','What can I say at Christmas?'],[
       'Merry Christmas! If you celebrate, I hope you enjoy your day. A kind greeting can help someone feel welcome.',
       'You can say Merry Christmas to someone who celebrates. Happy holidays is another friendly greeting.',
       'Different people may prefer different greetings. Listening to them is a kind choice.',
       'You could write a short greeting in a card. It can be simple and thoughtful.']),
      group('plans',['What will I do at Christmas?','What are my Christmas plans?','Do you know my Christmas plans?','What should I do on Christmas Day?'],[
       'I do not know your family plans. You can ask a grown up what is planned.',
       'You might choose one thing you would enjoy. A story or some music can be a quiet option.',
       'Other people may have different ideas. You can listen and help make a plan together.',
       'Plans can change. Ask your family if you are not sure what comes next.']),
      group('weather',['Does it always snow at Christmas?','Is Christmas always snowy?','Does it snow at Christmas?','Is it snowing at Christmas?'],[
       'Christmas is not snowy everywhere. Weather and seasons are different around the world.',
       'Some places have warm weather in December. A snowy Christmas picture does not describe every place.',
       'I do not have a weather report for your home. A grown up can help you check the local weather.',
       'You can enjoy a winter story even if there is no snow outside. Stories and real weather are different.']),
      group('feelings',['I am excited about Christmas','I feel excited about Christmas','I love Christmas','I like Christmas','I feel happy about Christmas'],[
       'That sounds exciting. We can talk about gifts, food, or music.',
       'People can look forward to different things. You could ask your family about one activity you enjoy.',
       'A story, some music, or time together can be part of a celebration. Different families make different choices.',
       'You do not have to feel excited all the time. You can tell a trusted grown up how you feel.'])]
    ha['groups'] += [
      group('activities',['What do people do at Halloween?','How do people celebrate Halloween?','What can I do for Halloween?','Tell me some Halloween activities'],[
       'Some people wear costumes, decorate pumpkins, or share stories. Other people choose not to celebrate.',
       'You could draw a gentle pumpkin face or read a story. Ask your grown up about your family plans.',
       'A costume or decoration can be silly instead of scary. You can choose what feels comfortable.',
       'You do not have to join every activity. It is fine to ask for a quieter choice.']),
      group('music',['Tell me about Halloween music','What music do people play at Halloween?','Halloween songs','What about Halloween music?'],[
       'Some people use music to make a Halloween mood. Music can sound playful, gentle, or mysterious.',
       'Different people like different sounds. You can choose quiet music if a sound feels too scary.',
       'The music button plays the tracks on this card. Pressing it leaves conversation mode.',
       'A long music press stops the music. It does not start again by itself.']),
      group('greeting',['Happy Halloween','I wish you a Happy Halloween','Wishing you a Happy Halloween','What can I say at Halloween?','How do I say Happy Halloween?'],[
       'Happy Halloween! If you celebrate, I hope you find an activity you enjoy.',
       'You can say Happy Halloween as a friendly greeting. Not everyone chooses to celebrate.',
       'If someone gives you a treat, a polite thank you is a good reply.',
       'You can be friendly without a scary surprise. Respect someone who prefers a quiet day.']),
      group('ghosts',['Are ghosts real?','What is a Halloween ghost?','Tell me about Halloween ghosts','Are Halloween monsters real?'],[
       'Ghosts and monsters are characters in many Halloween stories. A costume or decoration can look like one.',
       'A frightening picture is not proof that something is in your room. You can ask a trusted grown up to stay with you.',
       'You do not have to watch a scary story. A gentle story is another choice.',
       'We can talk about how a story is made. Stories can use sound and pictures to create a mood.']),
      group('food',['What do people eat at Halloween?','What about Halloween candy?','Tell me about Halloween food'],[
       'Some people give out sweets or other treats at Halloween. Different families make different choices about food.',
       'Ask your grown up to check a treat before you eat it. They know what foods are suitable for you.',
       'You can enjoy a story or a drawing instead of collecting treats. There is more than one way to join in.',
       'A polite thank you is a kind reply. You do not have to eat a treat to be polite.'])]
    for d in [ch,ha]:
        d['version']='EN-LIBRARY-005';d['scope']='finite supported holiday topics,not open-ended free chat';d['human_child_listening']='pending';(out/(d['holiday']+'.json')).write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    (out/'SOURCES.json').write_text(json.dumps({'facts_reused_from_previous_approved_candidate':True,'new_dialogue_wording':'Codex-authored bounded replies;not copied source prose','fact_sources':['https://www.loc.gov/item/today-in-history/december-25/','https://www.loc.gov/item/today-in-history/october-31/','https://americanenglish.state.gov/content-spotlight-halloween'],'personal_experiences_or_family_plans_invented':False,'removed_stale_own_story_reference':'owl bridge','removed_hardcoded_music_track_count':True},indent=2)+'\n')
    print({d['holiday']:{'topics':len(d['groups']),'registered_questions':sum(len(g['triggers']) for g in d['groups'])} for d in [ch,ha]})
if __name__=='__main__':main()
