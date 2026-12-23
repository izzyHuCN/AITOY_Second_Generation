"""D-093 matrix entry: the four scope-isolated CPU arms, run sequentially, no network.

2 scopes x 2 seeds. Every arm uses the same pool, the same locked sampling sequence for a given
seed, the same update count, the same distillation teacher and the same augmentation decisions.
"""
import argparse, json, subprocess, sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fit', default=str(Path(__file__).resolve().parent / 'fit93.py'))
    ap.add_argument('--bundle', required=True)
    ap.add_argument('--base-labels', required=True)
    ap.add_argument('--base-features', required=True)
    ap.add_argument('--add-labels', required=True)
    ap.add_argument('--add-features', required=True)
    ap.add_argument('--base-meta', nargs=2, required=True)
    ap.add_argument('--add-meta', required=True)
    ap.add_argument('--runs', required=True)
    ap.add_argument('--steps', type=int, default=160)
    ap.add_argument('--batch', type=int, default=16)
    ap.add_argument('--threads', type=int, default=4)
    ap.add_argument('--arm', choices=['clean', 'aug'], default='aug')
    ap.add_argument('--scopes', nargs='+', default=['head', 'last2'])
    ap.add_argument('--seeds', nargs='+', type=int, default=[9101, 9102])
    ap.add_argument('--tag', default='d93')
    ap.add_argument('--save-every', type=int, default=40)
    ap.add_argument('--max-seconds', type=float, default=0.0)
    ap.add_argument('--deps', nargs='*', default=[])
    a = ap.parse_args()
    runs = Path(a.runs).resolve()
    runs.mkdir(parents=True, exist_ok=True)
    summary, schedules = [], {}
    for seed in a.seeds:
        for scope in a.scopes:
            name = f'{a.tag}_{scope}_{seed}'
            cmd = [sys.executable, '-B', '-X', 'utf8', a.fit, '--bundle', a.bundle,
                   '--base-labels', a.base_labels, '--base-features', a.base_features,
                   '--add-labels', a.add_labels, '--add-features', a.add_features,
                   '--base-meta', *a.base_meta, '--add-meta', a.add_meta,
                   '--out', str(runs / name), '--name', name, '--scope', scope, '--arm', a.arm,
                   '--seed', str(seed), '--steps', str(a.steps), '--batch', str(a.batch),
                   '--threads', str(a.threads), '--save-every', str(a.save_every),
                   '--max-seconds', str(a.max_seconds), '--deps', *a.deps]
            print('run', name, flush=True)
            subprocess.run(cmd, check=True)
            j = json.loads((runs / name / 'receipt.json').read_text('utf8'))
            sched = [r['indices'] for r in j['log']]
            assert len(sched) == j['steps'] and all(len(s) == a.batch for s in sched)
            assert j['status'] == 'complete'
            if seed in schedules:
                assert schedules[seed] == sched, 'sampling sequence differs between arms of one seed'
            schedules[seed] = sched
            summary.append(dict(name=name, scope=scope, seed=seed, arm=a.arm, steps=j['steps'],
                                batch=a.batch, parameters=j['parameters'], total=j['total'],
                                bytes_changed=j['bytes_changed'], trial=j['trial'],
                                changed=len(j['changed']), coverage=j['coverage'], seconds=j['seconds']))
    (runs / f'{a.tag}_summary.json').write_text(json.dumps(summary, indent=2), 'utf8')
    print('matrix done', len(summary), flush=True)


if __name__ == '__main__':
    main()
