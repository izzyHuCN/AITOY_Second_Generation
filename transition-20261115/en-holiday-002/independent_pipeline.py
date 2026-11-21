"""Fault-injected scheduling review; synthetic producer/sink, never audio proof."""
import hashlib
import json
from pathlib import Path
import sys
import threading
import time
from review_paths import output_dir

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'english'))
import speech_pipeline as pipeline_module


class Token:
    def __init__(self):
        self.event = threading.Event()
    def cancel(self):
        self.event.set()
    def is_set(self):
        return self.event.is_set()


class Producer:
    def __init__(self, engine):
        self.engine = engine
    def token(self):
        return Token()
    def synthesize_into(self, text, slot, cancel):
        if text == 'fail':
            raise RuntimeError('injected model failure')
        for _ in range(2):
            if cancel.event.wait(.001):
                raise pipeline_module.SynthesisCancelled()
        self.engine.prepared += 1
        slot[:1200] = int(text)
        return 1200, {'duration_s': .05, 'prepare_ms': 2.0}


class Engine:
    def __init__(self):
        self.prepared = 0


class Sink:
    def __init__(self, block=False, fail=False):
        self.release = threading.Event()
        if not block:
            self.release.set()
        self.entered = threading.Event()
        self.flushed = threading.Event()
        self.played = []
        self.fail = fail
    def play(self, slot, count, cancel):
        self.entered.set()
        if self.fail:
            raise RuntimeError('injected output failure')
        before = int(slot[0])
        while not self.release.wait(.002):
            if cancel.is_set() or self.flushed.is_set():
                return
        if cancel.is_set() or self.flushed.is_set():
            return
        assert int(slot[0]) == before, 'Producer overwrote a consumer-owned slot'
        self.played.append(before)
    def flush(self):
        self.flushed.set()


def main():
    target = output_dir(Path(__file__).parent) / 'independent-pipeline.json'
    # Replace only the producer boundary in this isolated process; exercise the
    # delivered queues, slot ownership, completion and cancellation unchanged.
    pipeline_module.BoundedTTS = Producer
    checks = []
    def check(name, ok, actual=None):
        checks.append({'name': name, 'pass': bool(ok), 'actual': actual})

    for size in (0, 1, 2, 3, 17):
        engine, sink = Engine(), Sink()
        p = pipeline_module.SpeechPipeline(engine, sink)
        p.start([{'text': str(i)} for i in range(size)], 3)
        check(f'{size}_terminates', p.join(2))
        check(f'{size}_ordered_exactly_once', sink.played == list(range(size)), sink.played)
        check(f'{size}_no_error', p.error is None, str(p.error))
        check(f'{size}_all_slots_returned', p.free.qsize() == 3, p.free.qsize())

    engine, sink = Engine(), Sink(block=True)
    p = pipeline_module.SpeechPipeline(engine, sink)
    p.start([{'text': str(i)} for i in range(30)], 8)
    check('consumer_started', sink.entered.wait(1))
    time.sleep(.03)
    check('backpressure_at_three_slots', engine.prepared <= 3, engine.prepared)
    check('allocated_pcm_fixed_768KiB', sum(x.nbytes for x in p.slots) == 3*256*1024)
    try:
        p.start([{'text': '99'}], 9)
        rejected = False
    except RuntimeError:
        rejected = True
    check('new_generation_rejected_while_owned', rejected)
    p.cancel()
    check('cancel_joins_workers', p.join(2))
    check('cancel_returns_all_slots', p.free.qsize() == 3, p.free.qsize())
    check('cancel_does_not_play_queued_items', sink.played == [], sink.played)

    p.sink = Sink()
    p.start([{'text': '91'}, {'text': '92'}], 9)
    check('restart_after_cancel_terminates', p.join(2))
    check('restart_only_new_audio', p.sink.played == [91, 92], p.sink.played)

    for fault in ('producer', 'consumer'):
        sink = Sink(fail=fault == 'consumer')
        p = pipeline_module.SpeechPipeline(Engine(), sink)
        texts = ['0', 'fail', '2'] if fault == 'producer' else ['0', '1', '2']
        p.start([{'text': text} for text in texts], 11)
        check(f'{fault}_fault_terminates', p.join(2))
        check(f'{fault}_fault_recorded', isinstance(p.error, RuntimeError), str(p.error))
        check(f'{fault}_fault_returns_slots', p.free.qsize() == 3, p.free.qsize())

    live = [t.name for t in threading.enumerate() if t.name in ('nano-producer', 'pcm-consumer')]
    check('no_worker_leak', not live, live)
    report = {'kind': 'independent_fault_injected_scheduling', 'checks': checks,
              'passed': sum(x['pass'] for x in checks), 'total': len(checks),
              'real_nano_used': False, 'actual_audio_played': False,
              'S3_accepted': False, 'human_accepted': False,
              'reviewed_source_sha256': hashlib.sha256(Path(pipeline_module.__file__).read_bytes()).hexdigest()}
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'checks'}, ensure_ascii=False))
    return 0 if all(x['pass'] for x in checks) else 1


if __name__ == '__main__':
    raise SystemExit(main())
