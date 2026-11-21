"""Normal acquired/user-provided audio intake. No network or streaming extraction."""
from pathlib import Path
import argparse,csv,hashlib,json,subprocess,shutil,datetime,re,tempfile
ROOT=Path(__file__).resolve().parent.parent
DEFAULT_CATALOG=ROOT/'production_library/review-20261116-002/BGM_CANDIDATES_081.csv'
DEFAULT_ASSETS=ROOT/'production_library/prototype-assets/imported'
def file_sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()
def decode_probe(path):
    tmp=ROOT/'production_library/tmp';tmp.mkdir(exist_ok=True)
    with tempfile.TemporaryFile(dir=tmp) as errors:
        p=subprocess.Popen([str(ROOT/'english/tools/audio/ffmpeg.exe'),'-nostdin','-v','error','-protocol_whitelist','file,pipe','-i',str(path),'-f','s16le','-ac','1','-ar','24000','pipe:1'],stdout=subprocess.PIPE,stderr=errors,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        size=0
        while block:=p.stdout.read(65536):size+=len(block)
        code=p.wait();p.stdout.close();errors.seek(0);stderr=errors.read(4096).decode('utf8',errors='replace')
    if code or not size or size%2:raise RuntimeError('Audio decode failed: '+stderr[:350])
    return {'decoded_pcm_samples':size//2,'duration_s':size/48000,'sample_rate':24000,'channels':1,'speaker_opened':False,'whole_decoded_PCM_saved':False}
def import_audio(ident,path,basis,source_note,assets=DEFAULT_ASSETS,catalog=DEFAULT_CATALOG,expected_seconds=None):
    if not source_note.strip():raise ValueError('Source/provenance note required;no account/payment secrets')
    if basis not in ['user_provided','purchased_download','artist_offered_download','artist_cc_license']:raise ValueError('Unsupported acquisition basis')
    with Path(catalog).open(encoding='utf-8-sig',newline='') as f:entries={r['id']:r for r in csv.DictReader(f)}
    if ident not in entries:raise ValueError('Candidate id not in explicit catalog')
    path=Path(path).resolve()
    if not path.is_file() or path.suffix.lower() not in ['.mp3','.flac','.wav','.m4a','.ogg','.aac']:raise ValueError('Missing or unsupported source file')
    if path.stat().st_size>500000000:raise ValueError('Prototype single-file500MB cap exceeded;no partial copy')
    digest=file_sha(path);probe=decode_probe(path)
    if expected_seconds is not None and abs(probe['duration_s']-expected_seconds)>.5:raise ValueError('Source duration does not match expected full recording')
    target=Path(assets).resolve()/ident/digest[:16]/('source'+path.suffix.lower());target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists():
        if file_sha(target)!=digest:raise RuntimeError('Existing asset differs;never overwrite')
    else:shutil.copyfile(path,target)
    item=entries[ident];record={'imported_at':datetime.datetime.now().astimezone().isoformat(),'id':ident,'artist':item['artist'],'title':item.get('requested_title',item.get('title')),'source_path':str(path),'source_SHA256':digest,'source_bytes':path.stat().st_size,'asset_path':str(target),'acquisition_basis':basis,'source_note':source_note,'file_probe':probe,'full_duration_reference_s':expected_seconds,'completeness':'duration_matches_supplied_reference' if expected_seconds is not None else 'notindependentlyverified_noclipassumption','private_sample_technical_ready':True,'commercial_distribution_rights':'pending','child_listening_approval':'pending','copyright_signoff_used_to_block_decode':False,'input_changed':False}
    metadata=target.with_name('IMPORT.json');metadata.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    return record
def main():
    p=argparse.ArgumentParser();p.add_argument('--id',required=True);p.add_argument('--file',type=Path,required=True);p.add_argument('--basis',choices=['user_provided','purchased_download','artist_offered_download','artist_cc_license'],default='user_provided');p.add_argument('--source-note',required=True);p.add_argument('--expected-seconds',type=float);p.add_argument('--assets',type=Path,default=DEFAULT_ASSETS);a=p.parse_args()
    print(json.dumps(import_audio(a.id,a.file,a.basis,a.source_note,a.assets,expected_seconds=a.expected_seconds),ensure_ascii=False,indent=2))
if __name__=='__main__':main()
