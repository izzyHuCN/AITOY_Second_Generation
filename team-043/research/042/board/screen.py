"""042. No port lookup, driver, microphone, network, or file-based recording.
The caller injects a byte transport; the test suite supplies an in-memory peer."""
from pathlib import Path
import json,re,hashlib
P=Path(__file__).resolve().parent
O=P.parents[1]/'040/board'
book=json.loads((O/'map.json').read_bytes())
assets=json.loads((O/'assets.json').read_bytes())
ORDER=('Why is there wind?','How do people celebrate Christmas?',
       'How do people celebrate Christmas?','Why is there wind?')
def parse(line):return dict(re.findall(r'(\w+)=(\S+)',line))
def answer_bank():
    data=Path('build040_board/answers.adp').read_bytes()
    assert hashlib.sha256(data).hexdigest()==assets['audio_sha']
    assert hashlib.sha256((O/'map.json').read_bytes()).hexdigest()==assets['map_sha']
    return data
class Controller:
    def __init__(self,write,clock,record,bank):
        self.write=write;self.time=clock;self.record=record;self.bank=bank
        self.i=0;self.token=0;self.q=None;self.waiting=None
        self.enter('ready','点开始，等提示音后读这句。')
    def enter(self,state,text,seconds=0):
        self.state=state;self.status=text;self.since=self.time()
        self.deadline=self.since+seconds if seconds else None
        self.record(self.i+1,'state',state)
    def send(self,b):
        self.record(self.i+1,'tx',b.decode().strip() if len(b)<64 and self.state!='upload' else len(b))
        self.write(b)
    def fault(self):
        if self.state=='done':return
        self.enter('done','连接中断，本次已结束。')
        try:self.send(b'!')
        except Exception:pass
    def ack(self,why):
        self.waiting=why;self.enter('cancel','正在取消…' if why=='cancel' else '正在清除本次候选…',7)
        self.send(b'!')
    def finish_one(self,outcome):
        self.record(self.i+1,'outcome',outcome)
        msg={'miss':'已记录，无需重读。','skip':'已跳过。','cancel':'已取消。','expired':'确认已过期。','played':'播放结束。'}[outcome]
        self.enter('advance',msg,0.85)
    def action(self,key):
        if self.state in ('done','report','cancel','advance'):return
        if key=='cancel':
            if self.state=='upload' and self.block is not None:
                self.waiting='cancel';self.status='正在取消…';return
            self.ack('cancel');return
        if self.state=='ready' and key=='start' and self.time()-self.since>=0.35:
            self.token+=1;self.q=None;self.waiting=None
            self.enter('prep','请等提示音。',7);self.send(b'CAP\n')
        elif self.state=='confirm' and key=='skip':self.ack('skip')
        elif self.state=='confirm' and key=='yes' and self.time()-self.since>=0.35:
            self.enter('authorize','正在准备回答。',4)
            self.send(f'YES {self.token}\n'.encode())
    def tick(self):
        if not self.deadline or self.time()<self.deadline:return
        if self.state=='advance':
            if self.i==3:
                self.enter('report','四句已完成，正在保存结果。',15);self.send(b'REPORT\n')
            else:
                self.i+=1;self.enter('ready','点开始，等提示音后读这句。')
        elif self.state=='confirm':self.ack('expired')
        else:self.fault()
    def block_request(self):
        if self.waiting=='cancel':self.ack('cancel');return
        if self.pos==self.size:self.block=None;return
        self.block=min(1024,self.size-self.pos)
        self.send(f'BLOCK {self.token} {self.pos} {self.block}\n'.encode())
    def receive(self,line):
        if self.state=='done':return
        self.record(self.i+1,'rx',re.sub(r'free_text="[^"]*"','free_text="[omitted]"',line))
        d=parse(line);s=self.state
        if any(x in line for x in ('RESULT FAIL','Brownout','Guru Meditation','watchdog got triggered','check=FAIL','REJECT')):
            self.fault();return
        if s=='report':
            if 'RESULT PASS fail=0' in line:self.enter('done','四句已完成，谢谢。')
            return
        if s=='cancel':
            if line.startswith('CANCELLED '):self.finish_one(self.waiting)
            return
        if d.get('token')!=str(self.token):return
        if line.startswith('EXPIRED ') and s in ('confirm','authorize','upload'):
            self.finish_one('expired');return
        if line.startswith('LISTEN ') and s=='prep':self.enter('listen','请说',8)
        elif line.startswith('PROCESS ') and s=='listen':self.enter('infer','正在听懂',9)
        elif line.startswith('OFFER ') and s=='infer':
            self.q=int(d['q'])
            if self.q==-1:self.finish_one('miss')
            elif 0<=self.q<1000:self.enter('confirm','这是你问的吗？',19)
            else:self.fault()
        elif line.startswith('NEED ') and s=='authorize':
            self.id=int(d['id'])
            if not (0<=self.id<61 and book['questions'][self.q]['answer']==f'A{self.id+1:02d}'):self.fault();return
            self.pos=int(d['pos']);self.size=int(d['bytes']);self.offset=assets['offset'][self.id]
            if self.pos not in (0,self.size) or self.size!=(assets['length'][self.id]+1)//2:self.fault();return
            self.enter('upload','正在准备回答。',15);self.block_request()
        elif line.startswith('RECV ') and s=='upload':
            if not self.block or self.block<0 or int(d['pos'])!=self.pos:self.fault();return
            start=self.offset+self.pos
            payload=self.bank[start:start+self.block]
            self.pos+=self.block;self.block=-1;self.send(payload)
        elif line.startswith('ACK ') and s=='upload':
            if self.block!=-1 or self.pos!=int(d['pos']):self.fault();return
            self.block_request()
        elif line.startswith('PLAY_BEGIN ') and s=='upload':
            if self.pos!=self.size or int(d['id'])!=self.id:self.fault();return
            self.enter('play','正在播放',12)
        elif line.startswith('PLAYED ') and s=='play':
            if int(d['id'])!=self.id or int(d['frames'])!=assets['length'][self.id]:self.fault();return
            self.finish_one('played')
    def view(self):
        active=self.state not in ('done','report','advance','cancel')
        phrase=book['questions'][self.q]['text'] if self.state=='confirm' else ORDER[self.i]
        if self.state in ('done','report'):phrase=''
        return phrase,self.status,('开始' if self.state=='ready' else '是，播放' if self.state=='confirm' else ''),self.state=='confirm',active

class Screen:
    def __init__(self,root,c):
        import tkinter as tk
        self.c=c;self.root=root;self.version=None
        root.title('英文体验');root.geometry('840x440');root.minsize(640,400);root.configure(bg='#f5f8fa')
        self.caption=tk.Label(root,bg='#f5f8fa',fg='#176554',font=('Microsoft YaHei UI',16))
        self.caption.pack(pady=(60,12))
        self.phrase=tk.Label(root,wraplength=760,bg='#f5f8fa',fg='#14283d',font=('Segoe UI',26,'bold'))
        self.phrase.pack(expand=True,fill='x')
        root.bind('<Configure>',lambda e:self.phrase.configure(wraplength=max(560,e.width-70)) if e.widget==root else None)
        frame=tk.Frame(root,bg='#f5f8fa',height=100);frame.pack(pady=50)
        self.main=tk.Button(frame,bg='#146559',fg='white',font=('Microsoft YaHei UI',17),width=14,relief='flat',pady=9)
        self.skip=tk.Button(frame,text='跳过',font=('Microsoft YaHei UI',14),relief='flat',command=lambda:self.action('skip'))
        self.cancel=tk.Button(root,text='取消',font=('Microsoft YaHei UI',12),relief='flat',command=lambda:self.action('cancel'))
        self.cancel.place(relx=1,x=-20,y=16,anchor='ne')
        root.bind('<Escape>',lambda e:self.action('cancel'))
        self.paint()
    def action(self,key):
        self.c.action(key);self.paint()
    def paint(self):
        v=self.c.view()
        if self.version==v:return
        self.version=v;phrase,status,main,skip,active=v
        self.phrase.config(text=phrase);self.caption.config(text=status)
        self.cancel.config(state='normal' if active else 'disabled')
        self.main.pack_forget();self.skip.pack_forget()
        if main:
            key='start' if main=='开始' else 'yes'
            self.main.config(text=main,command=lambda:self.action(key));self.main.pack(side='left',padx=14)
        if skip:self.skip.pack(side='left',padx=14)



class WindowLoop:
    """Attach a queue of complete simulator lines. No transport is acquired here."""
    def __init__(self,root,controller,inbox):
        self.root=root;self.c=controller;self.inbox=inbox
        self.screen=Screen(root,controller)
        self.closing=False
        root.protocol('WM_DELETE_WINDOW',self.close)
    def close(self):
        if self.c.state=='done':
            self.root.destroy();return
        self.closing=True;self.c.action('cancel')
    def step(self):
        import queue
        try:
            for _ in range(128):
                try:line=self.inbox.get_nowait()
                except queue.Empty:break
                self.c.receive(line)
            self.c.tick()
        except (KeyError,ValueError,IndexError,OSError,TypeError):
            self.c.fault()
        if self.closing and self.c.state in ('advance','ready'):
            self.c.enter('done','已取消，测试结束。')
        self.screen.paint()
        if self.c.state!='done':self.root.after(40,self.step)

