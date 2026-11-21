"""Real classic text/nano + normally acquired music, separate private sample card."""
from pathlib import Path
import sys,json,hashlib,shutil,datetime,argparse
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'english'))
from engines import Engines
from content_preflight import preflight_story
from holiday_cards import ENGINE_ABI,VOICE

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);a=parser.parse_args()
    target=a.output.resolve()
    if not target.is_relative_to(ROOT/'production_library'):raise ValueError('Output must stay within production_library')
    target.mkdir(exist_ok=False);common=target/'common';common.mkdir()
    for sub in ['qa','system']:shutil.copytree(ROOT/'english/tf-card/common'/sub,common/sub)
    for holiday in ['christmas','halloween']:
        (target/holiday).mkdir();shutil.copyfile(ROOT/f'english/tf-card/{holiday}/dialogue.json',target/holiday/'dialogue.json')
    stories=json.loads((ROOT/'production_library/prototype_stories_001.json').read_text())['stories'];(common/'stories').mkdir();catalog=[];checks=[];engine=Engines()
    try:
        for row in stories:
            path=common/'stories'/(row['story_id']+'.txt');path.write_text(row['text']+'\n',encoding='utf8')
            checked=preflight_story(path,engine);meta=path.with_suffix('.segments.json');meta.write_text(json.dumps(checked,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
            source=ROOT/row['source'];catalog.append({'story_id':row['story_id'],'title':row['title'],'holiday':'general','aliases':row['aliases'],'text':path.relative_to(target).as_posix(),'segments':meta.relative_to(target).as_posix(),'author':row['author'],'source_title':row['source_title'],'edition':row['edition'],'original_source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'source_reference':row['source'],'adaptation':'faithfulabridgedEnglishsample,notverbatimoriginal','edits':row['edits'],'commercial_distribution_review':'pending_separate','human_editorial_and_listening':'pending'})
            checks.append({'id':row['story_id'],'segments':len(checked['segments']),'actual_nano_seconds':checked['total_audio_seconds'],'prepare_seconds':checked['total_prepare_seconds']})
            print(row['story_id'],len(checked['segments']),checked['total_audio_seconds'],flush=True)
    except Exception as exc:
        failure=ROOT/'transition-20261116/en-prototype-001/STORY_FIRST_FAILURE.json'
        if not failure.exists():failure.write_text(json.dumps({'error':str(exc),'commercial_signoff_was_not_gate':True},indent=2)+'\n')
        raise
    finally:engine.close()
    (common/'catalog.json').write_text(json.dumps({'stories':catalog,'voice_id':VOICE,'engine_abi':ENGINE_ABI,'content_version':'EN-PROTOTYPE-001','usage':'private_prototype_not_child_or_commercial_accepted'},ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    (common/'music').mkdir();tracks=[];credits=[]
    for ident in ['M055','M056']:
        imports=list((ROOT/f'production_library/prototype-assets/imported/{ident}').glob('*/IMPORT.json'))
        if len(imports)!=1:raise RuntimeError('Expected exactlyoneimportedrecording: '+ident)
        record=json.loads(imports[0].read_text());path=Path(record['asset_path']);targetfile=common/'music'/(ident+'.mp3');shutil.copyfile(path,targetfile)
        tracks.append({'music_id':ident,'title':record['title'],'artist':record['artist'],'file':targetfile.relative_to(target).as_posix(),'duration_seconds':record['file_probe']['duration_s'],'sha256':hashlib.sha256(targetfile.read_bytes()).hexdigest(),'acquisition_basis':record['acquisition_basis'],'commercial_distribution_review':'pending_separate','child_listening_approval':'pending','source_reference':record['source_note']})
        credits.append({'id':ident,'artist':record['artist'],'title':record['title'],'source':'https://aatcl.bandcamp.com/album/ep','license':'https://creativecommons.org/licenses/by-sa/4.0/','file_changed':False})
    (common/'music/SCORES_AND_SOURCES.json').write_text(json.dumps(tracks,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    (common/'music/CREDITS.json').write_text(json.dumps(credits,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    for holiday in ['christmas','halloween']:
        paths=[p for p in common.rglob('*') if p.is_file()]+[target/holiday/'dialogue.json']
        m={'product_id':'AIToy-English-Holiday','holiday_id':holiday,'locale':'en-US','voice_id':VOICE,'content_version':'EN-PROTOTYPE-001','engine_abi':ENGINE_ABI,'usage':'private_engineering_sample','child_or_commercial_release_accepted':False,'prototype_notice':'R&D sample;music/text listening and age review incomplete','files':{p.relative_to(target).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
        (target/holiday/'manifest.json').write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    result={'built_at':datetime.datetime.now().astimezone().isoformat(),'root':str(target),'stories':checks,'music_files':len(tracks),'classics_replace_original_story_fixtures_in_this_sample':True,'new_original_BGM_used':False,'commercial_signoff_blocks_private_preflight':False,'actual_audio_played':False,'GUI_microphone_or_flash_used':False,'human_listening_and_age_accepted':False,'active_default_card_overwritten':False}
    (ROOT/'transition-20261116/en-prototype-001/CARD_BUILD_RESULT.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print('Private classic prototype card built;no audible acceptance')
if __name__=='__main__':main()
