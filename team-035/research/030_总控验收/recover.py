from pathlib import Path
import hashlib
q=Path(__file__).resolve().parent
p=next(x for x in q.parents if x.name=='Second_Generation')/'build029_zd_ascii'
sha=lambda data:hashlib.sha256(data).hexdigest()
b=(p/'target/build/hw_es029.bin').read_bytes()
o=(p/'board_run/app_current_hw_es028_backup_0x10000_1MB.bin').read_bytes()
assert sha(o)=='12991015e4b533e06ee5ca36d16fb91b5f0dbace21c4db6ac08c286b1b052358'
assert sha(b)=='56ef768ce4730fb8b315e3a5bc9f7d0a7ddb5856ca6e931d5e670258dd52beac'
a=b+b'\xff'*(-len(b)%4096)
image=a+o[len(a):]
expected='53d7661796810f7ef1416ff9ef58fd578cb414b0f94d9cd6c85db4730d22c534'
assert len(image)==1048576 and sha(image)==expected
dest=q/'hw_es029_reconstructed_1MiB.bin'
if not dest.exists():
 with dest.open('xb') as f:f.write(image)
assert sha(dest.read_bytes())==expected
print(dest.name,expected)
