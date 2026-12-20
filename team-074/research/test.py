"""Generated signals and dummy labels only."""
import numpy as np
from calibration import fit
from noise74 import reduce
if not __debug__:raise RuntimeError('Assertions required')
silence=np.zeros(96000,dtype=np.int16)
assert not np.any(reduce(silence,'reduce'))
burst=silence.copy()
burst[3000:3090]=4000
assert not np.any(reduce(burst,'gain'))
tone=silence.copy()
tone[16000:48000]=np.rint(900*np.sin(np.arange(32000)*.11)).astype('i2')
for m in ['gain','reduce']:
 y=reduce(tone,m)
 assert y.dtype==tone.dtype and y.shape==tone.shape and not np.any(y[:10000]) and np.max(y)>900
z=np.zeros((10,6));z[:,0]=1;z[:,1]=np.arange(10)-4.5
w=fit(z,(z[:,1]>0).astype(float))
assert w[1]>0 and np.isfinite(w).all()
print('PASS synthetic control checks')
