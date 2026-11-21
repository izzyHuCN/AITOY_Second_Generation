from pathlib import Path
import json,hashlib,sys,random,zipfile
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'production_library/user-test-003'
sys.path.insert(0,str(ROOT/'english'))
from holiday_cards import validate_card
from holiday_dialogue import HolidayDialogue

# Resume the new, unshipped draft; both manifests must be rebuilt before loading
# HolidayDialogue, which correctly validates every installed holiday manifest.
first=Path(__file__).resolve().parent/'SAMPLE_FIRST_FAILURE.json'
if not first.exists():first.write_text(json.dumps({'stage':'first unshipped sample build','error':'Christmas updated before Halloween;HolidayDialogue found stale shared CREDITS SHA in Halloween manifest','fix':'Finish both manifests before loading either holiday;no validation weakened'},indent=2)+'\n')
assert OUT.is_dir() and not (OUT/'PACKAGE_MANIFEST.json').exists()
assert not list(OUT.rglob('M055.mp3'))
for holiday in ['christmas','halloween']:
    p=OUT/holiday/'manifest.json';m=json.loads(p.read_text());m['content_version']='EN-USER-TEST-003';files=[f for f in (OUT/'common').rglob('*') if f.is_file()]+[OUT/holiday/'dialogue.json'];m['files']={f.relative_to(OUT).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in files};p.write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
for holiday in ['christmas','halloween']:
    validate_card(OUT,holiday);d=HolidayDialogue(OUT,rng=random.Random(1),holiday=holiday);a=d.route('Tell me a story',now=0);b=d.route('Another story',now=1);assert a['action']==b['action']=='story' and a['story_id']!=b['story_id'];assert HolidayDialogue(OUT,holiday=holiday).route('Read the fox and the tiger')['story_id']=='S054'
(OUT/'run_sample.ps1').write_text("param([ValidateSet('christmas','halloween')][string]$Holiday='christmas')\n$ErrorActionPreference='Stop'\n$sampleLauncher=Join-Path $PSScriptRoot '..\\..\\english\\run.ps1'\nif (-not (Test-Path -LiteralPath $sampleLauncher)) { throw 'This content pack needs the existing Second_Generation/english runtime. Run from the original project folder.' }\n& $sampleLauncher -Holiday $Holiday -CardRoot $PSScriptRoot -Log\nexit $LASTEXITCODE\n",encoding='utf8')
(OUT/'试用说明.md').write_text('''# 共用经典内容测试子集 EN-USER-TEST-003

本包是当前可运行的少量内容，不是61篇故事／81首音乐全批完成包。依赖本机现有Second_Generation/english运行环境，从原目录运行run_sample.ps1；ZIP是内容包，不是独立便携程序。此轮未自动启动窗口、声卡或麦克风。

故事仍存文本，运行时由真实nano按自然句合成、三槽预加载播放。四篇经典忠实英文简写：龟兔赛跑、狮子与老鼠、狐假虎威、骄傲的狐狸与螃蟹，总计52段。它们是短篇，不能冒称15分钟经典长篇。两种节日共用同一份故事与音乐，仅各自对话文件不同。

音乐仅M056：aesthetics across the color line《4》，完整147.718秒，署名与官方CC BY-SA来源随包。待人工听审，不宣称儿童验收。已知粗口的M055、版本／完整性待审的M006均未放入；旧工程和素材未删除或覆盖。

Talk长按0.6秒开关，先问候／告别；Music短按开／下一首，长按停。可试Read the fox and the tiger、Tell me a story、Another story。当前ASR不因增加故事文本而自动提高正确率。

PowerShell：
& 'C:\\AITOY_NEW\\Second_Generation\\production_library\\user-test-003\\run_sample.ps1' -Holiday christmas

万圣改-Holiday halloween。关闭旧演示窗口后再启动，避免两个窗口争用音频设备。本轮仅校验内容包和文字路由，未进行有声播放、人工听审或S3／实卡测试。
''',encoding='utf8')
files=[f for f in OUT.rglob('*') if f.is_file()];manifest={'task':'EN-USER-TEST-003','usage':'adult_user_functional_sample_not_child_or_product_acceptance','shared_common_for_two_holidays':True,'stories':4,'segments':52,'music_files':1,'music_id':'M056','classic_longstory_15min_included':False,'runtime_dependency':'existing Second_Generation/english runtime','GUI_or_audio_opened_in_build':False,'files':{f.relative_to(OUT).as_posix():{'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()} for f in files}};(OUT/'PACKAGE_MANIFEST.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
archive=ROOT/'production_library/EN-USER-TEST-003.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
    for f in OUT.rglob('*'):
        if f.is_file():z.write(f,f.relative_to(OUT).as_posix())
with zipfile.ZipFile(archive) as z:assert z.testzip() is None
old=json.loads((ROOT/'transition-20261116/en-prototype-001/FROZEN.json').read_text());bad=[n for n,v in old['files'].items() if hashlib.sha256((ROOT/n).read_bytes()).hexdigest()!=v['sha256']];assert not bad
result={'sample_root':str(OUT),'ZIP':str(archive),'ZIP_bytes':archive.stat().st_size,'ZIP_sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'ZIP_CRC_passed':True,'both_card_manifests_validated':True,'generic_named_another_story_passed':True,'old204_frozen_unchanged':True,'stories':4,'segments':52,'music':1,'audio_played':False,'runtime_source_changed':False,'first_draft_failure_preserved':True};(Path(__file__).resolve().parent/'USER_SAMPLE_BUILD.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8');print(json.dumps(result,ensure_ascii=False))
