"""D-093 native evaluation: stock O V2 A and the four trial models.

Datasets: the old 091 dev set (770 rows, diagnosis only, never trained on) and the new blind holdout
(367 clips x normal/weak). Aggregates only are written to --out; per-sample transcripts stay local.
"""
import argparse, csv, json, re, sys, time, collections
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import native93 as N

TARGET = ['happy', 'mad', 'sad', 'miss', 'not', 'hungry']


def tokens(s):
    return re.findall("[a-z']+", s.lower().replace('\u2019', "'"))


def align(ref, hyp):
    n, m = len(ref), len(hyp)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        dp[i][0] = i
    for j in range(m + 1):
        dp[0][j] = j
    for i in range(1, n + 1):
        ri = ref[i - 1]
        row, prev = dp[i], dp[i - 1]
        for j in range(1, m + 1):
            row[j] = min(prev[j] + 1, row[j - 1] + 1, prev[j - 1] + (ri != hyp[j - 1]))
    i, j, s, ins, dele = n, m, 0, 0, 0
    while i > 0 or j > 0:
        if i > 0 and j > 0 and dp[i][j] == dp[i - 1][j - 1] + (ref[i - 1] != hyp[j - 1]):
            s += ref[i - 1] != hyp[j - 1]
            i -= 1; j -= 1
        elif i > 0 and dp[i][j] == dp[i - 1][j] + 1:
            dele += 1; i -= 1
        else:
            ins += 1; j -= 1
    return s, ins, dele


def load_set(kind, root):
    if kind == 'dev':
        info = json.loads((root / '091/asr/eval.json').read_bytes())
        return info['samples'], root / '091/asr/eval.pcm', info['sha']
    info = json.loads((root / '093/D/work/blind93.json').read_bytes())
    return info['samples'], root / '093/D/work/blind93.pcm', info['sha']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', required=True, help='真人定向采集 directory')
    ap.add_argument('--models', nargs='+', required=True, help='name=path')
    ap.add_argument('--sets', nargs='+', default=['dev', 'blind'])
    ap.add_argument('--out', required=True)
    ap.add_argument('--rows-out', required=True, help='local per-sample transcript file')
    a = ap.parse_args()
    root = Path(a.root).resolve()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    rows_path = Path(a.rows_out).resolve()
    rows_path.parent.mkdir(parents=True, exist_ok=True)
    rows_path.write_text('', encoding='utf-8')  # this file is rewritten on every run
    agg_rows, word_rows, spk_rows = [], [], []
    first = True
    t0 = time.time()
    for spec in a.models:
        name, path = spec.split('=', 1)
        model, digest = N.load_model(path)
        for kind in a.sets:
            samples, pcm_path, pcm_sha = load_set(kind, root)
            groups = collections.defaultdict(collections.Counter)
            wstat = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
            spk = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0, 0]))
            with pcm_path.open('rb') as f, rows_path.open('a', encoding='utf-8', newline='') as rf:
                w = csv.writer(rf)
                if rows_path.stat().st_size == 0:
                    w.writerow(['model', 'set', 'pool', 'mode', 'rank', 'speaker', 'key', 'ref', 'greedy', 'lm', 'frames'])
                for s in samples:
                    f.seek(s['offset'])
                    y = f.read(s['bytes'])
                    r = N.forward(model, y)
                    ref = tokens(s['ref'])
                    w.writerow([name, kind, s['pool'], s['mode'], s['rank'], s.get('speaker', 'dev'), s.get('key', ''), s['ref'], r['greedy'], r['lm'], r['frames']])
                    for dec in ('greedy', 'lm'):
                        hyp = tokens(r[dec])
                        S, I, D = align(ref, hyp)
                        g = groups[(s['pool'] + '_' + s['mode'], dec)]
                        g.update(n=1, words=len(ref), sub=S, ins=I, dele=D, err=S + I + D, exact=int(S + I + D == 0))
                        kw = set(s['key'].split()) & set(ref)
                        g.update(kw=len(kw), kw_hit=len(set(hyp) & kw))
                        sp = spk[(s['pool'] + '_' + s['mode'], dec)][s.get('speaker', 'dev')]
                        sp[0] += S + I + D; sp[1] += len(ref); sp[2] += 1
                        for word in TARGET:
                            c = wstat[(s['pool'] + '_' + s['mode'], dec)][word]
                            inref = word in ref
                            c['n_ref'] += inref
                            c['hit'] += inref and word in hyp
                            c['false_alarm'] += (not inref) and word in hyp
            for (ds, dec), g in sorted(groups.items()):
                agg_rows.append(dict(model=name, model_sha=digest, set=kind, subset=ds, decoder=dec,
                                     n=g['n'], words=g['words'], sub=g['sub'], ins=g['ins'], dele=g['dele'],
                                     err=g['err'], wer=round(100 * g['err'] / g['words'], 3), exact=g['exact'],
                                     kw=g['kw'], kw_hit=g['kw_hit']))
            for (ds, dec), words in sorted(wstat.items()):
                for word, c in words.items():
                    word_rows.append(dict(model=name, set=kind, subset=ds, decoder=dec, word=word,
                                          n_ref=c['n_ref'], hit=c['hit'], miss=c['n_ref'] - c['hit'],
                                          false_alarm=c['false_alarm']))
            for (ds, dec), people in sorted(spk.items()):
                spk_rows.append(dict(model=name, set=kind, subset=ds, decoder=dec, speakers=len(people)))
        first = False
        N.finish()  # the engine keeps one model loaded; release it before the next one
        print('model done', name, round(time.time() - t0, 1), flush=True)
    N.finish()

    def save(fname, rs):
        with (out / fname).open('w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(rs[0]))
            w.writeheader(); w.writerows(rs)

    save('eval93_agg.csv', agg_rows)
    save('eval93_words.csv', word_rows)
    save('eval93_speakers.csv', spk_rows)
    (out / 'eval93_run.json').write_text(json.dumps(dict(models=a.models, sets=a.sets, seconds=round(time.time() - t0, 1)), indent=2), 'utf8')
    print('done', round(time.time() - t0, 1), flush=True)


if __name__ == '__main__':
    main()
