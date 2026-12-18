from audit28 import *
import math,struct
a=read(d/'027/Harness-D/out/ANSWER_CACHE_ITEMS.csv')
lib=read(d.parent/'新版1000句审阅稿.csv')
assert len(lib)==1000 and len(a)==61
answers=[x['answer_text'] for x in a]
assert len(set(answers))==61
def packtext(t):
 b=t.encode('utf8')
 return struct.pack('<H',len(b))+b
binary=bytearray(b'SQA1'+struct.pack('<HH',len(lib),len(a)))
for t in answers:binary.extend(packtext(t))
for t in lib:
 binary.extend(struct.pack('<H',answers.index(t['英文回答'])))
 for k in ['编号','意图','上文意图','英文说法']:binary.extend(packtext(t[k]))
p=q/'qa1000.bin';p.write_bytes(binary)
b=p.read_bytes();off=8
def take():
 global off
 n=struct.unpack_from('<H',b,off)[0];off+=2
 text=b[off:off+n].decode('utf8');off+=n
 return text
ans=[take() for _ in a]
for t in lib:
 n=struct.unpack_from('<H',b,off)[0];off+=2
 assert ans[n]==t['英文回答']
 for k in ['编号','意图','上文意图','英文说法']:assert take()==t[k]
assert off==len(b)
free=1728839680
avg=sum(int(x['wav_bytes']) for x in a)/61
reserve=50000000
sched=(q/'schedule.bin').stat().st_size
data=[]
for n in [1000,2000,5000,10000]:
 for ratio in [.061,.2,1]:
  m=round(n*ratio)
  # one answer audio per unique response; conservative one extra cluster per file
  estimate=math.ceil(avg*m)+32768*m+math.ceil((len(b)+sched)*n/1000)+reserve
  data.append(dict(questions=n,answers=m,raw_MB=round(avg*m/1e6,2),budget_MB=round(estimate/1e6,2),remaining_MB=round((free-estimate)/1e6,2)))
dump('tf_budget.csv',data)
print(len(b),sched,avg)
for x in data:print(*x.values())
