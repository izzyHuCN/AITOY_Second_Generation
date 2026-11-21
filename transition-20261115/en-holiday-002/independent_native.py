"""Snapshot the delivered DLL and verify fixed-slot real nano without audio I/O."""
import ctypes as C
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time
import wave
from review_paths import output_dir

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).with_name('native-review')
sys.path.insert(0, str(ROOT / 'english'))
import numpy as np
import engines
from bounded_tts import BoundedTTS, SLOT_BYTES, NativeCancel, SynthesisCancelled


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    global OUT
    OUT = output_dir(OUT)
    OUT.mkdir(exist_ok=True)
    for relative in ('build/babytalk_host.dll', 'models/citrinet256_int4.mmrt'):
        source = ROOT / 'english' / relative
        before = sha(source)
        dest = OUT / relative
        dest.parent.mkdir(exist_ok=True)
        shutil.copyfile(source, dest)
        assert sha(dest) == before == sha(source), 'Input changed during snapshot; retry after build'
    engines.ROOT = OUT
    engine = engines.Engines()
    tts = BoundedTTS(engine)
    checks = []
    records = []

    def ck(name, ok, actual=None):
        checks.append({'name': name, 'pass': bool(ok), 'actual': actual})

    # The initial past-tense probe was rejected: 'went' is absent from gold.
    # Keep first-independent-native-failure.json; do not silently drop that word.
    for i, text in enumerate(('Hello, little friend.', 'The little bear is home.', 'The moon is bright.')):
        slot = np.full(SLOT_BYTES // 2, 23456, dtype=np.int16)
        n, stats = tts.synthesize_into(text, slot, tts.token())
        ck(f'{i}_real_nonzero_pcm', n > 0 and bool(np.any(slot[:n])))
        ck(f'{i}_at_most_five_seconds', n <= 120000, n)
        ck(f'{i}_no_write_outside_actual_audio', bool(np.all(slot[n:] == 23456)))
        ck(f'{i}_actual_native_callback', stats['callbacks'] > 0, stats)
        records.append({'text': text, **stats})
        if i == 0:
            with wave.open(str(OUT / 'new_bounded_nano.wav'), 'wb') as wav:
                wav.setnchannels(1);wav.setsampwidth(2);wav.setframerate(24000)
                wav.writeframes(slot[:n].tobytes())

    slot = np.full(SLOT_BYTES // 2, 23456, dtype=np.int16)
    token = tts.token();token.cancel()
    try:
        tts.synthesize_into('Hello.', slot, token)
        cancelled = False
    except SynthesisCancelled:
        cancelled = True
    ck('pre_cancel_is_honored', cancelled)
    ck('pre_cancel_did_not_touch_buffer', bool(np.all(slot == 23456)))
    try:
        tts.synthesize_into('zqxvxx.', slot, tts.token())
        rejected = False
    except RuntimeError:
        rejected = True
    ck('unknown_word_is_explicit_failure', rejected)

    raw = np.full(128, 23456, dtype=np.int16)
    flag = C.c_int32(0);stats = (C.c_double*8)()
    # Deliberately insufficient output capacity: neither an overwrite nor a
    # silently truncated successful reply is acceptable.
    rc = engine.dll.host_tts_into(b'Hello.', raw.ctypes.data_as(C.POINTER(C.c_int16)), 8, C.byref(flag), stats)
    ck('tiny_capacity_explicit_failure', rc == -104, rc)
    ck('tiny_capacity_preserves_guard', bool(np.all(raw[8:] == 23456)))
    n, stats = tts.synthesize_into('Hello.', slot, tts.token())
    ck('recovery_after_overflow', n > 0)

    report = {'kind': 'independent_actual_native_fixed_slot', 'passed': sum(x['pass'] for x in checks),
              'total': len(checks), 'checks': checks, 'syntheses': records,
              'dll_sha256': sha(OUT/'build/babytalk_host.dll'),
              'model_sha256': sha(OUT/'models/citrinet256_int4.mmrt'),
              'audio_device_opened': False, 'microphone_opened': False,
              'S3_accepted': False, 'human_listening_accepted': False}
    (OUT/'RESULT.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('checks', 'syntheses')}, ensure_ascii=False))
    return 0 if all(x['pass'] for x in checks) else 1


if __name__ == '__main__':
    raise SystemExit(main())
