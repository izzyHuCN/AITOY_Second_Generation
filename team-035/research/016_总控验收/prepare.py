from pathlib import Path as P
import json,shutil
out=P(__file__).resolve().parent/'trainer17'
out.mkdir(exist_ok=True)
d=out.parents[1]
common=(d/'../../handoff/zcode-ctc/common.py').read_text(encoding='utf8')
p7=(d/'zcode-asr-007/pipeline7.py').read_text(encoding='utf8')
cfg=json.loads((d/'zcode-analysis-011/PIPELINE.json').read_text())
assert cfg['param_hash']=='06ba6c1b4ce7c054' and not cfg['dc_removal'] and not cfg['pad']['enable']
src=d/'016/ZCode-A/zd_ctc_trainer'
shutil.copyfile(src/'ctc_model.py',out/'ctc_model.py')
def part(s,a,b):return s[s.index(a):s.index(b,s.index(a))]
f='import re,math,torch\nimport numpy as np\nSR=16000\nCFG='+repr({'trim':cfg['trim']})+'\n'+part(common,'CHARS =','def load_rows')+part(common,'def normalize','def split_scenes')+part(common,'def mel_filterbank','def load_audio')+part(p7,'def _rms_frames','def pad(')
(out/'frontend.py').write_text(f,encoding='utf8')
s=(src/'train_ctc.py').read_text(encoding='utf8')
s=s[s.index('import argparse'):]
s=s.replace(part(s,'VOCAB =','def sha_file'),'from frontend import VOCAB,encode,trim,CFG,logmel\n').replace(part(s,'def encode','def label_repeats'),'').replace(part(s,'def logmel','def read_wav16'),'')
s=s.replace('if not wav.is_absolute():','if wav.is_absolute() or ".." in wav.parts or "\\\\" in r["wav"] or not (p.parent/wav).resolve().is_relative_to(p.parent): raise ValueError("relative POSIX path required")\n        if not wav.is_absolute():')
s=s.replace('zd-ctc-v1','ctc17-p7').replace('args = ap.parse_args()', 'ap.add_argument("--device",choices=["cuda","cpu"],required=True)\n    args = ap.parse_args()\n    if args.init and args.resume: ap.error("choose one checkpoint")').replace('if not args.manifest and not args.resume:', 'if not args.manifest:').replace('is required unless you resume','is required')
s=s.replace('model = ctc_model.build()','model = ctc_model.build().to(args.device)').replace('weights_only=False','weights_only=True').replace('model.load_state_dict(ck["model"])','if ck.get("vocab")!=VOCAB or ck.get("pipeline")!="06ba6c1b4ce7c054": raise ValueError("incompatible checkpoint")\n        model.load_state_dict(ck["model"])')
s=s.replace('random.Random(args.seed + start)','random.Random(args.seed)\n    if args.resume:\n        if ck["manifest_sha256"]!=man_sha or ck["batch"]!=args.rows_per_step: raise ValueError("resume mismatch")\n        rng.setstate(ck["rng"])\n    if args.steps<=start: raise ValueError("no new steps")')
s=s.replace('logmel(read_wav16(r["wav"]))','logmel(trim(read_wav16(r["wav"]),CFG)[0])').replace('if feat.shape[0] <','if model.conv_len(feat.shape[0]) <').replace('torch.from_numpy(feat)','feat').replace('                    continue','                    raise ValueError("invalid CTC row")').replace('model(x, lengths=lens)','model(x.to(args.device), lengths=lens)').replace('torch.tensor([lab])','torch.tensor([lab],device=args.device)').replace('total.backward()', 'if not torch.isfinite(total): raise FloatingPointError("loss")\n            total.backward()').replace('model.parameters(), 5.0','model.parameters(), 5.0, error_if_nonfinite=True')
s=s.replace('torch.__version__','str(torch.__version__)').replace('torch.save({"model":','torch.save({"pipeline":"06ba6c1b4ce7c054","batch":args.rows_per_step,"rng":rng.getstate(),"model":').replace('str(man_p) if man_p else None','man_p.name').replace('"event": "start",','"event": "start","device":str(next(model.parameters()).device),')
(out/'train.py').write_text(s,encoding='utf8')
