"""Whole-story actual native generation through fixed slots; silent, not playback."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'english'))
import engines
from speech_pipeline import SpeechPipeline


class HashSink:
    def __init__(self):
        self.hash = hashlib.sha256()
        self.samples = 0
        self.blocks = 0
    def play(self,slot,n,cancel):
        if cancel.is_set():
            return
        self.hash.update(memoryview(slot[:n]))
        self.samples += n
        self.blocks += 1
    def flush(self):
        pass


def main():
    # Snapshot prepared by independent_native.py keeps this separate from an
    # in-progress rebuild and avoids holding the implementation DLL open.
    engines.ROOT = HERE/'native-review'
    engine = engines.Engines()
    path = ROOT/'english/tf-card/common/stories/lantern_path.segments.json'
    doc = json.loads(path.read_text('utf-8'))
    source = ROOT/'english/tf-card/common/stories/lantern_path.txt'
    assert hashlib.sha256(source.read_bytes()).hexdigest() == doc['source_sha256']
    sink = HashSink();events = []
    p = SpeechPipeline(engine,sink,lambda name,**values:events.append({'event':name,**values}))
    p.start(doc['segments'],37)
    joined = p.join(90)
    if not joined:
        p.cancel();p.join(5)
    expected_samples = sum(r['samples']+r.get('pause_ms',0)*24 for r in doc['segments'])
    numbers = [item['number'] for item in p.records]
    checks = {
        'workers_joined':joined,
        'no_pipeline_error':p.error is None,
        'all_segments_exact_order':numbers == list(range(len(doc['segments']))),
        'exact_preflight_sample_total':sink.samples == expected_samples,
        'at_least_900_seconds_generated':sink.samples/24000 >= 900,
        'all_three_slots_returned':p.free.qsize() == 3,
        'allocated_pcm_exact_768KiB':sum(s.nbytes for s in p.slots) == 786432,
    }
    report = {'kind':'actual_nano_whole_story_fast_hash_sink_not_real_time_playback',
              'checks':checks,'passed':sum(checks.values()),'total':len(checks),
              'segments':sink.blocks,'audio_equivalent_s':sink.samples/24000,
              'pcm_sha256':sink.hash.hexdigest(),'source_sha256':doc['source_sha256'],
              'segment_document_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
              'prepare_s':sum(i['stats']['prepare_ms'] for i in p.records)/1000,
              'microphone_opened':False,'actual_audio_played':False,
              'real15minute_playback_accepted':False,'S3_accepted':False,
              'error':str(p.error) if p.error else None}
    (HERE/'independent-story.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))
    return 0 if all(checks.values()) else 1


if __name__ == '__main__':
    raise SystemExit(main())
