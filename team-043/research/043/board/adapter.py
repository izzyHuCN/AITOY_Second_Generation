"""Transport injection only. No discovery, open, flash, audio or automatic fallback."""
import sys,os,time,json,hashlib,uuid,re,csv,queue
from pathlib import Path
P=Path(__file__).resolve().parent
O=P.parents[1]/'042/board'
sys.path.insert(0,str(O))
import screen,compare
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def preflight():
    if not __debug__:raise RuntimeError('assertions required')
    for line in (O/'SHA256SUMS').read_text().splitlines():assert sha(O/line[66:])==line[:64]
    for k,v in json.loads((O/'dependencies.json').read_bytes()).items():assert sha(Path(k))==v,k
    bank=screen.answer_bank()
    a=screen.assets
    assert len(a['length'])==len(a['offset'])==len(a['decoded_fnv'])==61
    assert len(screen.book['questions'])==1000 and len(screen.book['answers'])==61
    pos=0
    for off,n in zip(a['offset'],a['length']):
        assert off==pos and 0<n<=256000
        pos+=(n+1)//2
    assert pos==len(bank)==3402976 and compare.fnv(bank)==a['afnv']
    return bank
class Checked(screen.Controller):
    def __init__(self,*args):
        self.lines=[];self.pending_traces=set()
        super().__init__(*args)
    def receive(self,line):
        d=screen.parse(line)
        if line.startswith('TIMING '):
            self.pending_traces.add(int(d['token']))
        if self.state=='report':
            self.lines.append(line)
            if 'RESULT PASS fail=0' in line:
                traces=compare.traces(self.lines)
                if not self.pending_traces.issubset(traces):raise ValueError('missing turn')
                if any(not 1<=n<=self.token for n in traces):raise ValueError('unexpected trace')
                self.record(self.i+1,'trace_check',sorted(traces))
        if self.state=='cancel' and line.startswith('CANCELLED ') and d.get('token')!=str(self.token):
            return
        if line.startswith('PLAY_BEGIN') and self.state not in ('upload','cancel'):
            raise ValueError('unauthorized playback')
        if line.startswith('OFFER ') and self.state=='infer' and d.get('token')==str(self.token):
            if not -1<=int(d['q'])<1000:raise ValueError('invalid ID')
        super().receive(line)
class Link:
    """Single-thread cooperative pump, bounded queues. Caller supplies an already
    authorized nonblocking stream. read returns None for idle and b'' for EOF."""
    def __init__(self,stream,bank,clock,mode,simulation,*,approved=False,verified=False):
        if not simulation and not (approved and verified):raise PermissionError('WAIT_REVIEW')
        assert mode in ('warm43','demand42')
        self.stream=stream;self.bank=bank;self.clock=clock;self.mode=mode;self.sim=simulation
        self.path=P/'runs'/('sim-' if simulation else 'local-')
        self.path=self.path.with_name(self.path.name+uuid.uuid4().hex[:12]);self.path.mkdir(parents=True)
        self.log=(self.path/'events.jsonl').open('x',encoding='utf8')
        self.state='hello';self.tx=queue.Queue(16);self.rx=queue.Queue(256)
        self.buf=bytearray();self.part=b'';self.c=None;self.pos=0;self.sent=0;self.got=0;self.pre_rx=0
        self.start=clock();self.deadline=self.start+8;self.warm_start=None;self.warm_ms=None
        self.abort=False;self.events=[];self.result=None;self.verified_report=False
        self.payload=0;self.count=0
        (self.path/'INCOMPLETE').write_text('No verified final trace and PASS')
    def note(self,i,k,v):
        row=dict(t=round(self.clock()-self.start,6),round=i,event=k,value=v)
        self.events.append(row);print(json.dumps(row,ensure_ascii=False),file=self.log,flush=True)
        if k=='trace_check':self.verified_report=True
    def enqueue(self,b):
        if not b or len(b)>8192:raise ValueError('bad packet')
        self.tx.put_nowait(bytes(b))
    def armed(self):
        self.state='run'
        self.c=Checked(self.enqueue,self.clock,self.note,self.bank)
        self.warm_bytes=self.sent;self.pre_rx=self.got
    def part_request(self):
        self.qty=min(8192,len(self.bank)-self.pos)
        self.enqueue(f'PART {self.pos} {self.qty}\n'.encode());self.state='receipt'
    def line(self,s):
        if self.state=='run':
            if self.mode=='warm43' and s.startswith('NEED '):
                d=screen.parse(s)
                if d['pos']!=d['bytes']:raise ValueError('unexpected cold cache')
            self.c.receive(s);return
        self.note(0,'control',s[:128])
        if self.clock()>self.deadline:raise TimeoutError
        self.deadline=self.clock()+6
        if self.state=='hello':
            if self.mode=='demand42' and s=='WAIT042 used=0':self.armed();return
            if self.mode!='warm43' or s!='WAIT043 used=0 cold=1':raise ValueError('wrong protocol or stale session')
            self.warm_start=self.clock();self.enqueue(b'WARM43\n');self.state='warm'
        elif self.state=='warm' and s==f'WARM43 size={len(self.bank)}':self.part_request()
        elif self.state=='receipt' and s==f'PART_READY {self.pos}':
            self.enqueue(self.bank[self.pos:self.pos+self.qty]);self.state='ack'
        elif self.state=='ack' and s==f'PART_OK {self.pos+self.qty}':
            self.pos+=self.qty;self.count+=1
            if self.pos==len(self.bank):self.state='commit'
            elif self.abort:self.finish('warm_cancelled')
            else:self.part_request()
        elif self.state=='commit' and s==f"WARM_OK count=61 bytes={len(self.bank)} fnv={screen.assets['afnv']}":
            self.warm_ms=round(1000*(self.clock()-self.warm_start),3)
            if self.abort:self.finish('warm_cancelled');return
            self.note(0,'warm_verified',self.warm_ms);self.armed()
        else:raise ValueError('invalid response')
    def action(self,key):
        if self.result:return
        try:
            if self.c:self.c.action(key)
            elif key=='cancel':self.abort=True
        except Exception as ex:self.finish(type(ex).__name__)
    def pump(self):
        if self.result:return
        try:
            if not self.c and self.clock()>self.deadline:raise TimeoutError
            if not self.c and self.warm_start is not None and self.clock()-self.warm_start>600:raise TimeoutError
            for _ in range(16):
                if not self.part:
                    if self.tx.empty():break
                    self.part=self.tx.get_nowait();self.by=self.clock()+3
                if self.clock()>self.by:raise TimeoutError
                n=self.stream.write(self.part)
                if n is None or n==0:break
                if not 0<n<=len(self.part):raise IOError
                self.sent+=n;self.part=self.part[n:]
            b=self.stream.read(4096)
            if b==b'':raise EOFError
            if b:
                self.buf.extend(b);self.got+=len(b)
                while b'\n' in self.buf:
                    line,_,self.buf=self.buf.partition(b'\n')
                    if len(line)>2048:raise ValueError('overlong record')
                    self.rx.put_nowait(line.rstrip(b'\r').decode('ascii'))
                if len(self.buf)>2048:raise ValueError('overlong record')
            while not self.rx.empty() and not self.result:self.line(self.rx.get_nowait())
            if self.c and not self.result:
                self.c.tick()
                if self.c.state=='done':
                    ok=self.verified_report and self.c.i==3 and self.c.lines[-1].endswith('RESULT PASS fail=0')
                    self.finish('complete' if ok else 'unverified')
        except Exception as ex:self.finish(type(ex).__name__)
    def finish(self,reason):
        if self.result:return
        if reason!='complete':
            try:self.stream.write(b'!')
            except Exception:pass
        try:self.stream.close()
        except Exception:reason='close_error'
        self.result=dict(reason=reason,simulated=self.sim,mode=self.mode,tx=self.sent,rx=self.got,
                         pre_tx=getattr(self,'warm_bytes',self.sent),pre_rx=self.pre_rx,warm_payload=self.pos,blocks=self.count,warm_ms=self.warm_ms,
                         report=self.verified_report,acoustic_first_sound_ms=None)
        self.note(0,'finished',self.result);self.log.close()
        (self.path/'status.json').write_text(json.dumps(self.result,indent=2))
        if reason=='complete':
            (self.path/'INCOMPLETE').write_text('Verified report and PASS; simulation='+str(self.sim))
            (self.path/'INCOMPLETE').rename(self.path/'VERIFIED')
    def __enter__(self):return self
    def __exit__(self,*exc):
        if not self.result:self.finish('interrupted')
def attach(root,link):
    """Called only after preflight, consent, identity check and independent warm-up."""
    if link.state!='run' or link.result:raise RuntimeError('not ready')
    w=screen.Screen(root,link.c)
    def close():
        if not link.result:link.finish('user_exit')
        root.destroy()
    root.protocol('WM_DELETE_WINDOW',close)
    def poll():
        try:
            link.pump()
            if link.result and link.result['reason']!='complete':
                link.c.state='done';link.c.status='本次未完成，已停止。'
            w.paint()
            if not link.result:root.after(10,poll)
        except Exception:
            link.finish('window_error');raise
    poll()
if __name__=='__main__':print('WAIT_REVIEW')



