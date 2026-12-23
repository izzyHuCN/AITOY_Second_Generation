"""D-093 readback check: re-open every exported trial model and re-verify it against the stock model.

Checks per run: file digest, header/normalisation identity, that only the authorised tensors differ,
that the changed tensors equal the trained (and for head.weight the 8-bit quantised) values, and that
two arms sharing a seed used the identical sampling sequence. Writes a JSON + CSV summary.
"""
import argparse, csv, hashlib, json, os, sys
from pathlib import Path


def sha(f):
    with open(f, 'rb') as h:
        return hashlib.file_digest(h, 'sha256').hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bundle', required=True)
    ap.add_argument('--deps', nargs='*', default=[])
    ap.add_argument('--runs', required=True)
    ap.add_argument('--names', nargs='+', required=True)
    ap.add_argument('--out-json', required=True)
    ap.add_argument('--out-csv', required=True)
    a = ap.parse_args()
    bundle = Path(a.bundle).resolve()
    os.chdir(bundle)
    sys.path[:0] = [str(bundle)] + [str(Path(d).resolve()) for d in a.deps]
    import numpy as np
    import torch
    from tnm_read import read_tnm
    from quant_ops import fq_weight

    stock_path = bundle / 'oido_v2a.tnm'
    stock_bytes = np.fromfile(stock_path, 'u1')
    stock_model, h0, mu0, std0, pieces0 = read_tnm(stock_path)
    before = stock_model.state_dict()
    rows, schedules, ok_all = [], {}, True
    for name in a.names:
        run = Path(a.runs).resolve() / name
        rec = json.loads((run / 'receipt.json').read_text('utf8'))
        trial = run / 'trial.tnm'
        raw = np.fromfile(trial, 'u1')
        digest_ok = sha(trial) == rec['trial']
        model, h, mu, std, pieces = read_tnm(trial)
        after = model.state_dict()
        changed = [k for k, v in before.items() if not torch.equal(v, after[k])]
        authorised = set(rec['trainable'])
        only_authorised = set(changed) <= authorised
        header_ok = (h == h0 and torch.equal(mu, mu0) and torch.equal(std, std0) and pieces == pieces0)
        value_ok = True
        for k in rec['trainable']:
            want = fq_weight(after[k], 8) if k == 'head.weight' else after[k]
            if not torch.allclose(after[k], want, atol=1e-6, rtol=1e-5):
                value_ok = False
        bytes_changed = int((raw != stock_bytes).sum())
        sched = [r['indices'] for r in rec['log']]
        seed = rec['seed']
        same_seed = schedules.setdefault(seed, sched) == sched
        header_untouched = not (raw[:64] != stock_bytes[:64]).any()
        entry = dict(name=name, scope=rec['scope'], seed=seed, arm=rec['arm'], steps=rec['steps'],
                     digest_ok=digest_ok, header_ok=header_ok, header_untouched=header_untouched,
                     only_authorised_changed=only_authorised, values_ok=value_ok,
                     bytes_changed=bytes_changed, bytes_changed_receipt=rec['bytes_changed'],
                     changed_keys=len(changed), authorised_keys=len(authorised),
                     unchanged_keys=len(before) - len(changed),
                     parameters=rec['parameters'], total=rec['total'],
                     same_schedule_as_seed_peer=same_seed,
                     distinct_clips=rec['coverage']['distinct_clips'],
                     distinct_speakers=rec['coverage']['distinct_speakers'],
                     distinct_sentences=rec['coverage']['distinct_sentences'],
                     distinct_word_types=rec['coverage']['distinct_word_types'],
                     seconds=rec['seconds'])
        entry['ok'] = all([digest_ok, header_ok, header_untouched, only_authorised, value_ok,
                           bytes_changed == rec['bytes_changed'], same_seed])
        ok_all &= entry['ok']
        rows.append(entry)
    Path(a.out_json).write_text(json.dumps(dict(all_ok=ok_all, runs=rows), indent=2), 'utf8')
    with Path(a.out_csv).open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    print('readback all_ok', ok_all)
    for r in rows:
        print(r['name'], r['ok'], 'changed', r['changed_keys'], '/', r['authorised_keys'], 'bytes', r['bytes_changed'])


if __name__ == '__main__':
    main()
