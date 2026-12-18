"""Frame-only offline comparison. No raw reconstruction or prediction."""
from pathlib import Path
import sys,csv,struct,math,json,statistics,hashlib
P=Path(__file__).resolve().parent
F=struct.Struct('<9HBBf')
def fnv(b):
    h=0xcbf29ce484222325
    for v in b:h=((h^v)*0x100000001b3)&0xffffffffffffffff
    return '%016X'%h
def runs(mask):
    out=[]
    for i,x in enumerate(mask):
        if x and (i==0 or not mask[i-1]):out.append([i,i+1])
        elif x:out[-1][1]=i+1
    return out
def f32(x):return struct.unpack('<f',struct.pack('<f',x))[0]
def crop(mask):
    ids=[i for i,b in enumerate(mask) if b]
    return (max(0,ids[0]-5),min(len(mask),ids[-1]+6)) if ids else (0,len(mask))
def p7(r):
    peak=max(r);v=sorted(r);pos=(len(v)-1)*.2;i=int(pos)
    p20=v[i]+(v[math.ceil(pos)]-v[i])*(pos-i)
    def mask(floor):return [x>max(f32(floor),f32(peak*f32(.08))) for x in r]
    base=mask(.02);wide=mask(.005)
    length=lambda bounds:bounds[1]-bounds[0]+1
    w=peak<.04 and p20<.005 and length(crop(wide))*2>=length(crop(base))*3
    m=wide if w else base
    return m,p20,peak
def compare(r,alternate):
    mask,p20,peak=p7(r)
    alt=alternate(tuple(r),tuple(mask))
    assert len(alt)==len(mask)
    a,b=crop(mask);c,d=crop(alt)
    return dict(p20=p20,peak=peak,first=next((i for i,x in enumerate(mask) if x),None),last=next((i for i in reversed(range(len(mask))) if mask[i]),None),start_hits=sum(mask[:5]),end_hits=sum(mask[-5:]),active=runs(mask),p7_samples=[a*320,b*320],shadow_samples=[c*320,d*320],changed=(a,b)!=(c,d))
def diagnostic_only(r,m):
    # Test fixture, not a recommended production crop.
    return [bool(x and ((i>0 and m[i-1]) or (i+1<len(m) and m[i+1]))) for i,x in enumerate(m)]
def traces(lines):
    out={};active=None
    for line in lines:
        if line.startswith('TRACE '):
            d=dict(x.split('=') for x in line.split()[1:])
            active=int(d['token']);assert active not in out and int(d['bytes'])==7200
            out[active]=dict(data=bytearray(),flush=[],hash=d['fnv'])
        elif line.startswith('FLUSH '):
            row=list(map(int,line.split()[1:]));assert row[0]==len(out[active]['flush'])
            out[active]['flush'].append(row)
        elif line.startswith('F '):
            _,offset,h=line.split();data=out[active]['data']
            assert int(offset)==len(data) and len(h)==400;data.extend(bytes.fromhex(h))
        elif line.startswith('TRACE_END '):
            assert int(line.split('=')[1])==len(out)
            break
    else:raise ValueError('missing TRACE_END')
    for token,v in out.items():
        buf=v.pop('data')
        assert len(buf)==7200 and fnv(buf)==v['hash'] and len(v['flush'])==5
        rows=list(F.iter_unpack(buf));r=[x[-1] for x in rows]
        m,_,_=p7(r)
        assert [int(x) for x in m]==[x[9] for x in rows]
        v.update(compare(r,diagnostic_only));v['rows']=rows
    return out
if __name__=='__main__':
    lines=(P/'synthetic.log').read_text().splitlines()
    test=traces(lines)
    assert len(test)==4
    for t,x in test.items():
        assert x['active']==[[0,1],[70,125],[175,200],[299,300]]
        assert x['rows'][0][2]==1 and x['rows'][0][5]==0 and x['rows'][0][6]>0
        assert x['p7_samples']==[0,96000] and x['shadow_samples']==[20800,65600]
    try:traces([x for x in lines if not x.startswith('F 200 ')])
    except AssertionError:pass
    else:raise AssertionError('missing frame accepted')
    (P/'synthetic_diagnostics.json').write_text(json.dumps(test,indent=1))
    import os,ctypes as ct,subprocess as sp
    B=Path('build042_board').resolve()
    tools=Path('english/tools/llvm-mingw-20261104-ucrt-x86_64/bin').resolve()
    os.environ['PATH']=str(tools)+os.pathsep+os.environ['PATH']
    os.environ['TMP']=os.environ['TEMP']=str(B)
    os.add_dll_directory(str(tools))
    (B/'stats.cpp').write_text('''#include "dialog.h"
#include "diag.h"
#include "p7trim036.h"
#include <algorithm>
extern "C" __declspec(dllexport) void summarize(const int16_t *x,float *dest,int *bounds){
 P7Trim036 t{};p7trim036::choose_trim(x,96000,&t);
 Trace042 tr{};finish042(tr,x,std::max(t.floor_x1000/1000.f,(float)t.peak*.08f));
 for(int i=0;i<300;i++)dest[i]=tr.frame[i].exact;
 bounds[0]=t.a;bounds[1]=t.b;
}''')
    sp.run([tools/'clang++.exe','-O3','-fno-fast-math','-ffp-contract=off','-shared','-I'+str(B/'pair'),'-I'+str(B/'pair/target/main'),'stats.cpp','-o','stats.dll'],cwd=B,check=True)
    summarize=ct.CDLL(str(B/'stats.dll')).summarize
    summarize.argtypes=[ct.c_void_p]*3;summarize.restype=None
    D=P.parents[1];rows=[]
    for group,session in [('035','20261216_235415'),('036','20261217T044800Z')]:
        refs=csv.DictReader((D/f'036/ZCode-D/results/pc_ref_{group}_session/PC_REFERENCE_036.csv').open(encoding='utf-8-sig'))
        for k,ref in enumerate(refs,1):
            raw=(D/f'{group}/ZCode-D/results/real_mic_{group}/session_{session}/audio/T{k:02d}_1.raw16k.pcm').read_bytes()
            assert len(raw)==192000 and hashlib.sha256(raw).hexdigest()==ref['pcm_sha256']
            levels=(ct.c_float*300)();bounds=(ct.c_int*2)()
            summarize(raw,levels,bounds)
            result=compare(list(levels),diagnostic_only)
            assert result['p7_samples']==list(bounds)==[int(ref['trim_a']),int(ref['trim_b'])]
            rows.append(dict(group=group,item=k,**result))
    assert len(rows)==24
    (P/'paired.json').write_text(json.dumps(rows,indent=1))
    print('P7 exact',len(rows),'fixture boundary changes',sum(x['changed'] for x in rows))
