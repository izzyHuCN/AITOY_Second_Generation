"""Three-slot deadline model from measured host segments; not S3/audio evidence."""
import json
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[2]


def simulate(rows, scale=1):
    if not rows:
        raise ValueError('No segments')
    prepare = [r['prepare_ms']/1000*scale for r in rows]
    duration = [r['samples']/24000+r.get('pause_ms',0)/1000 for r in rows]
    ready = []
    for p in prepare[:min(2,len(rows))]:
        ready.append((ready[-1] if ready else 0)+p)
    ends = []
    gaps = []
    start = ready[-1]
    for i in range(len(rows)):
        if i >= 2:
            # Slot i % 3 is reusable only after its earlier consumer finishes.
            release = ends[i-3] if i >= 3 else 0
            ready.append(max(ready[i-1],release)+prepare[i])
        earliest = ends[-1] if ends else start
        gap = max(0,ready[i]-earliest)
        gaps.append(gap)
        ends.append(max(earliest,ready[i])+duration[i])
    return {'segments':len(rows),'nominal_audio_s':sum(duration),
            'prepare_s':sum(prepare),'rtf':sum(prepare)/sum(duration),
            'startup_s':start,'unexpected_gap_count':sum(x>.001 for x in gaps),
            'unexpected_gap_s':sum(gaps),'largest_gap_s':max(gaps),
            'host_timing_scale':scale,'actual_playback':False,'S3_measured':False}


def main():
    # The model must detect an unsustainable producer even with prebuffering.
    fast = [{'prepare_ms':1000,'samples':96000}]*30
    slow = [{'prepare_ms':6000,'samples':96000}]*30
    assert simulate(fast)['unexpected_gap_count'] == 0
    assert simulate(slow)['unexpected_gap_count'] > 0
    reports = []
    for path in sorted((ROOT/'english/tf-card/common/stories').glob('*.segments.json')):
        doc = json.loads(path.read_text('utf-8'))
        reports.append({'story_file':path.name,
                        'scenarios':[simulate(doc['segments'],scale) for scale in (1,10,100)]})
    if not reports:
        raise RuntimeError('Real preflight reports not available yet')
    out = Path(__file__).with_name('deadline-review.json')
    report = {'kind':'model_of_measured_host_timing_not_real_playback',
              'model_selfchecks':{'fast_no_stall':True,'sustained_slow_producer_detected':True},
              'stories':reports,'S3_accepted':False,'audible_continuity_accepted':False}
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))


if __name__ == '__main__':
    main()
