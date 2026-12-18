"""Python 3.10+, a C++17 compiler, and the files in this directory. Offline only."""
from pathlib import Path
import argparse,hashlib,json,os,shutil,subprocess,sys,tempfile,wave
here=Path(__file__).resolve().parent
def check():
    if sys.byteorder!='little':raise RuntimeError('little-endian host required')
    if hashlib.sha256((here/'F80000.bin').read_bytes()).hexdigest()!='97130605552b2e1c88235a9bdde97a7473850a17ae89d10fc019e96ed6b8f7eb':
        raise ValueError('invalid F80000')
    qa=list(map(json.loads,(here/'bank.jsonl').read_bytes().splitlines()))
    if len(qa)!=1000 or any(r['id']!=f'V{i:04}' for i,r in enumerate(qa,1)) or len({r['intent'] for r in qa})!=61:raise ValueError('bank mismatch')
    return qa
def compile_demo(path):
    cc=os.getenv('CXX') or shutil.which('clang++') or shutil.which('g++')
    if not cc:raise RuntimeError('set CXX to the full path of clang++ or g++')
    sources=sorted(f.name for f in (here/'native').iterdir() if f.suffix in ('.c','.cpp'))
    args=[cc,'-std=c++17','-x','c++','-O3','-ffp-contract=off',*sources,'-o',str(path)]
    if os.name=='nt':args.append('-static')
    subprocess.run(args,cwd=here/'native',check=True)
def infer(path,pcm=None):
    s=subprocess.run([str(path),'test' if pcm is None else 'pcm'],cwd=here,check=True,
        input=pcm,capture_output=True).stdout.decode('ascii').strip()
    if s=='audio_guard':return None
    return list(map(int,s.split()))
def main():
    p=argparse.ArgumentParser()
    p.add_argument('wav',nargs='*',type=Path)
    args=p.parse_args()
    qa=check()
    with tempfile.TemporaryDirectory() as td:
        path=Path(td)/('demo.exe' if os.name=='nt' else 'demo')
        compile_demo(path)
        result=infer(path)
        if not result or result[:4]!=[968,698,450,0] or result[5:]!=[0,48000,301,151]:
            raise ValueError(('unexpected synthetic result',result))
        if infer(path,bytes(32000)) is not None:raise ValueError('silence guard')
        print('F80000 OK | synthetic V0968 V0698 V0450 | silence rejected')
        for i,f in enumerate(args.wav,1):
            with wave.open(str(f),'rb') as w:
                if (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())!=(1,2,16000,'NONE') or not 1600<=w.getnframes()<=160000:
                    raise ValueError('use 0.1 to 10 seconds, mono 16 kHz PCM16 WAV')
                data=w.readframes(w.getnframes())
                if len(data)!=2*w.getnframes():raise ValueError('incomplete WAV')
            result=infer(path,data)
            if result is None:
                print(i,'retry (quiet or clipped)')
                continue
            first,second,third,base,route,a,b,frames,t=result
            print(i,'original offer',bool(base),'043',('retry','confirm','ask topic','check feeling','control')[route],
                  'kept ms',(b-a)/16,'frames',frames)
            for j in (first,second,third):
                r=qa[j-1]
                print(r['id'],r['intent'],r['question'])
if __name__=='__main__':main()
