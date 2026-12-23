"""D-093 native inference: host-side engine only, no device, no upload.

Same call shape as 091/asr/replay.py (090/board/host83.dll + the upstream LM), reimplemented so that
nothing outside 093/D is written and no 089/091 module (which would redirect temp/cache dirs) is imported.
Local-only step: the DLL and the LM are not part of any upload package.
"""
import ctypes as c
import hashlib
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
D0 = Path(os.environ.get('D093_D0', HERE.parents[2]))  # 093/D/ready -> 真人定向采集
R = D0.parents[3]
DLL = Path(os.environ.get('D093_DLL', D0 / '090/board/host83.dll'))
LM = Path(os.environ.get('D093_LM', R / 'source-led/upstream/oido_v2.tlm'))


class Item(c.Structure):
    _fields_ = [('i', c.c_int), ('v', c.c_float)]


class Out(c.Structure):
    _fields_ = [('lm', c.c_char * 4096), ('raw', c.c_char * 4096), ('nf', c.c_int), ('k', c.c_int),
                ('best', Item * 3), ('t', c.c_int64), ('r', c.c_int64)]


def pad(x):
    return x.ljust((len(x) + 4095) // 4096 * 4096, b'\xff')


_lib = None
_lm = None


def lib():
    global _lib, _lm
    if _lib is None:
        _lib = c.CDLL(str(DLL))
        _lib.host84.argtypes = [c.c_char_p] * 3 + [c.c_int, c.POINTER(Out)] + 5 * [c.c_int]
        _lm = pad(LM.read_bytes())
    return _lib


def forward(model, y):
    """model: padded model bytes; y: 16 kHz mono signed 16-bit little-endian bytes."""
    l = lib()
    out = Out()
    l.step88(320)
    rc = l.host84(model, _lm, y, len(y) // 2, c.byref(out), 0, 0, 0, 0, 0)
    assert rc == 0, rc
    return dict(frames=out.nf, greedy=out.raw.decode(), lm=out.lm.decode())


def finish():
    global _lib
    if _lib is not None:
        _lib.finish84()
        _lib = None


def load_model(path):
    raw = Path(path).read_bytes()
    return pad(raw), hashlib.sha256(raw).hexdigest()
