from pathlib import Path
import shutil,json,hashlib,sys,zipfile
ROOT=Path(__file__).resolve().parents[2];BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'english'))
from holiday_cards import validate_card
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    out=ROOT/'production_library/user-test-004';shutil.copytree(ROOT/'production_library/user-test-003',out)
    # This is a new unshipped pack; prior package/ZIP and card inputs are kept.
    old_package=out/'PACKAGE_MANIFEST.json'
    if old_package.exists():old_package.rename(out/'PRIOR_PACKAGE_MANIFEST_003.json')
    pre=json.loads((BASE/'S007-NATIVE-PREFLIGHT.json').read_text());assert not pre['failures'] and pre['total_audio_seconds']>=900
    text=(BASE/'S007-text-edited.txt').read_text().strip();segments=pre['segments'];assert ''.join(s['text'] for s in segments).replace(' ','')==text.replace(' ','')
    story=out/'common/stories/S007.txt';story.write_text(text+'\n',encoding='utf8');doc={'source':str(story),'source_sha256':sha(story),'voice':'en_us_e12nano','segments':segments,'total_audio_seconds':pre['total_audio_seconds'],'total_prepare_seconds':sum(s['prepare_ms'] for s in segments)/1000,'PCM_saved':False,'runtime_slot_budget_bytes':786432,'human_listening':'pending','real_playback':'pending'}
    (out/'common/stories/S007.segments.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    credits={'story_id':'S007','title':'The Ugly Duckling','author':'Hans Christian Andersen','source_url':'https://www.gutenberg.org/ebooks/27200','source_book':'Fairy Tales of Hans Christian Andersen','translator':'Not named in captured front matter;exact translation attribution still to verify','source_file_sha256':sha(ROOT/'harness/en-classics-intake-002/sources/andersen27200.txt'),'body_heading_line':34588,'next_main_heading_line':34947,'edits':pre['edits'],'adaptation':'Full source plot/body with logged dictionary and natural-clause punctuation edits;not verbatim edition or new plot','age_and_listening':'adult_engineering_listening_pending;source includes bullying,hunting and distress','commercial_rights':'pending_separate_from_engineering'}
    (out/'common/stories/S007.SOURCE_AND_EDITS.json').write_text(json.dumps(credits,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    source=(ROOT/'harness/en-classics-intake-002/sources/andersen27200.txt').read_text(encoding='utf-8-sig');license_start=source.find('*** END OF THE PROJECT GUTENBERG');assert license_start>0
    (out/'common/stories/S007.SOURCE_LICENSE.txt').write_text(source[license_start:],encoding='utf8')
    catalog_path=out/'common/catalog.json';catalog=json.loads(catalog_path.read_text());catalog['stories'].append({'story_id':'S007','title':'The Ugly Duckling','holiday':'general','aliases':['the ugly duckling','ugly duckling','the duckling story'],'text':'common/stories/S007.txt','segments':'common/stories/S007.segments.json','author':'Hans Christian Andersen','source_reference':'https://www.gutenberg.org/ebooks/27200','source_and_edits':'common/stories/S007.SOURCE_AND_EDITS.json','human_editorial_and_listening':'pending','commercial_distribution_review':'pending_separate'});catalog['content_version']='EN-USER-TEST-004';catalog_path.write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    original=ROOT/'harness/en-media-discovery-002/workers/g4/audio/M006/DanseMacabre_PhiladelphiaSymphonyOrch_IA_CC0.mp3';check=json.loads((ROOT/'transition-20261116/hardware-content-003/M006_HOSTED_FILE_COMPARISON.json').read_text());assert check['matches_complete_hosted_file'] and len(original.read_bytes())==check['actual_bytes']
    music=out/'common/music/M006.mp3';shutil.copyfile(original,music)
    tracks_path=out/'common/music/SCORES_AND_SOURCES.json';tracks=json.loads(tracks_path.read_text());tracks.append({'music_id':'M006','title':'Danse macabre, Op. 40 — 1925 historical recording test','artist':'Philadelphia Symphony Orchestra / Stokowski (IA metadata);composition Camille Saint-Saëns','file':'common/music/M006.mp3','duration_seconds':419.04,'sha256':sha(music),'acquisition_basis':'user_provided_Harness_workspace_recording;archive_item_CC0_label_recorded_not_global_rights_verdict','source_reference':'https://archive.org/details/PhiladelphiaSymphonyOrchestra-DanseMacabre','completeness':'matches_complete_hosted_item_file_by_size_MD5_SHA1;not_independent_original_master_verification','commercial_distribution_review':'pending_separate','child_listening_approval':'pending','sample_recording_selection':'adult technical listening candidate,not final production master'});tracks_path.write_text(json.dumps(tracks,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    p=out/'common/music/CREDITS.json';c=json.loads(p.read_text());c.append({'id':'M006','composer':'Camille Saint-Saëns','recording':'Philadelphia Symphony Orchestra, Victor6505 A+B,1925 per archive item','source':'https://archive.org/details/PhiladelphiaSymphonyOrchestra-DanseMacabre','metadata_license_label':'CC0 1.0','rights_independently_accepted':False,'file_changed':False});p.write_text(json.dumps(c,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    for holiday in ['christmas','halloween']:
        p=out/holiday/'manifest.json';m=json.loads(p.read_text());m['content_version']='EN-USER-TEST-004';files=[f for f in (out/'common').rglob('*') if f.is_file()]+[out/holiday/'dialogue.json'];m['files']={f.relative_to(out).as_posix():sha(f) for f in files};p.write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    for holiday in ['christmas','halloween']:validate_card(out,holiday)
    (out/'试用说明.md').write_text('''# EN-USER-TEST-004：故事入口修复与经典长篇试听

本卡实际5篇故事文本、2个音乐文件；不是61篇／81首全清单完成包。两节日共用common故事与音乐，仅对话覆盖不同。依赖当前Second_Generation/english环境。旧卡和旧ZIP保留。

新增The Ugly Duckling《丑小鸭》长篇：554个自然句／分句，真实nano预检合计1385.33秒（约23分05秒），故事仍存文本、播放时逐段合成和预加载，没有整篇故事PCM。全文覆盖、词典替换和分句编辑有记录；这是成人工程试听稿，原作包含欺凌、狩猎和困境，适龄与人工听审未完成。

新增M006为1925《骷髅之舞》历史录音候选419.04秒，完整托管文件大小与MD5／SHA1吻合、全文件静音解码通过；录音最终版本和儿童听审仍未接受。M056《4》完整147.718秒保留。M055已知粗口曲目未装。

关闭旧窗口，运行本目录run_sample.ps1。界面显示本卡实际数量及故事下拉列表；可选The Ugly Duckling后点“直接点播故事”，走相同原生合成／有界流水线。该入口绕过ASR，仅验证故事播放，不能算语音识别成功；结束后保持对话模式收音。Talk短按可停止、长按0.6秒关闭并告别。

语音可试Can you tell me a story?、Read the ugly duckling、Tell me a story。遇到类似stary／storiog的模糊识别会先确认，请答Yes please或No；原始转写保留，不冒称模型识别已改善。当前没有圣诞专属故事时，会明确询问是否听共用故事，不再误报已听完。

PowerShell：
& 'C:\\AITOY_NEW\\Second_Generation\\production_library\\user-test-004\\run_sample.ps1' -Holiday christmas

万圣改-Holiday halloween。用户尚未完成本新版长篇有声试听；本轮未自动打开GUI、声卡、麦克风或串口，未完成S3实卡验收。ZIP为内容包，不能脱离现有english运行时独立启动。
''',encoding='utf8')
    data={'task':'EN-USER-TEST-004','stories':5,'music_files':2,'long_story_id':'S007','long_story_segments':len(segments),'nominal_real_nano_seconds':pre['total_audio_seconds'],'all61_81_complete':False,'actual_human_playback_passed':False,'files':{f.relative_to(out).as_posix():{'bytes':f.stat().st_size,'sha256':sha(f)} for f in out.rglob('*') if f.is_file()}};(out/'PACKAGE_MANIFEST.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8');print(json.dumps({k:v for k,v in data.items() if k!='files'},ensure_ascii=False))
if __name__=='__main__':main()
