from verify31 import *
import shutil,tarfile
base=d/'030/ZCode-A/pure_public_package'
pkg=q/'public31'
(pkg/'data').mkdir(exist_ok=True,parents=True)
for n in ['model_x1.py','frontend.py','pipeline.json']:shutil.copyfile(base/n,pkg/n)
src=(base/'public_train.py').read_text(encoding='utf8')
def edit(a,b):
 global src
 assert src.count(a)==1,a
 src=src.replace(a,b)
edit('    args = ap.parse_args()', '''    ap.add_argument('--device',choices=['cpu','cuda'],required=True)
    args = ap.parse_args()
    if args.device=='cuda' and not torch.cuda.is_available():
        print('CUDA_UNAVAILABLE: refusing CPU fallback')
        return 6
    device=torch.device(args.device)''')
edit('net = model_x1.CTCNet(64, 96, 64)', '''net = model_x1.CTCNet(64, 96, 64).to(device)
    if next(net.parameters()).device.type!=device.type: raise RuntimeError('device mismatch')
    meta.update(device=args.device,lr=args.lr)
    print('DEVICE',device,torch.cuda.get_device_name(0) if device.type=='cuda' else 'cpu',flush=True)''')
edit('logits = net(x, lengths=lens)','''logits = net(x.to(device), lengths=lens)
            if logits.device.type!=device.type: raise RuntimeError('wrong output device')''')
edit('torch.tensor([it[3]], dtype=torch.long)','torch.tensor([it[3]], dtype=torch.long, device=device)')
edit('5.0))','5.0,error_if_nonfinite=True))')
edit('            log.flush()', '''            log.flush()
            if step%100==0:
                tmp=Path(str(args.out)+'.part')
                save_ckpt(tmp,net,opt,rng,step,meta)
                tmp.replace(args.out)''')
edit('    ck_sha = save_ckpt(args.out, net, opt, rng, args.steps, meta)', '''    tmp=Path(str(args.out)+'.part')
    ck_sha=save_ckpt(tmp,net,opt,rng,args.steps,meta)
    tmp.replace(args.out)''')
edit('"event": "start",','"event": "start", "device": args.device,')
(pkg/'public_train.py').write_text(src,encoding='utf8')
ok={x['sample_id']:x['sha256'] for x in read(d/'029_总控验收/public_intersection_local_review.csv')}
rows=[]
for x in read(z/'PUBLIC_MANIFEST_EXT_031.csv'):
 if x['source_id']!='LIBRISPEECH':continue
 if x['usage'] not in ['a_phrase','c_general_trial']:continue
 assert x['source_id']=='LIBRISPEECH' and x['cloud_permission']=='proven_cc_by' and x['file_sha256']==ok[x['sample_id']]
 path=d/x['audio_relpath']
 assert path.resolve().is_relative_to(d/'012-output/Harness-A/audio/wav16') and re.fullmatch('LBS-[0-9-]+',x['sample_id'])
 x['audio_relpath']='data/'+x['sample_id']+'.wav'
 raw=path.read_bytes()
 assert hashlib.sha256(raw).hexdigest()==x['file_sha256']
 (pkg/x['audio_relpath']).write_bytes(raw);rows.append(x)
assert len(rows)==len(set(x['pcm_sha256'] for x in rows))==2920
dump('public31/manifest.csv',rows)
(pkg/'ATTRIBUTION.md').write_text("""# LibriSpeech train-clean-100 subset
Vassil Panayotov, Guoguo Chen, Daniel Povey and Sanjeev Khudanpur, LibriSpeech (2015).
https://www.openslr.org/12/ — https://creativecommons.org/licenses/by/4.0/
Selected utterances converted to mono 16 kHz WAV with text normalization. Source IDs and links are in manifest.csv. No endorsement implied.
""",encoding='utf8')
files=['model_x1.py','frontend.py','pipeline.json','public_train.py','manifest.csv','ATTRIBUTION.md']+[x['audio_relpath'] for x in rows]
with tarfile.open(q/'public31.tar.gz','w:gz',compresslevel=1) as tar:
 for name in files:tar.add(pkg/name,arcname='public31/'+name,recursive=False)
print(len(rows),len({x['speaker'] for x in rows}),sum(float(x['duration_s']) for x in rows)/3600)
