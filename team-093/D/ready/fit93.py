"""D-093 training entry: scope-isolated fine-tuning of the stock O V2 A acoustic model.

Derived from the frozen 091 training bundle (091/asr/gpu/fit.py). Differences, all deliberate:
  * --scope isolates what is trainable: head only, last-two-layer norm/depthwise only, or both (092 recipe).
  * sampling is weighted without replacement inside an epoch (coverage first), locked by --seed.
  * CPU execution with a fixed thread count; the 092 bundle pinned one thread for the GPU run.
  * the training pool is 091 public clips plus the qualified 092/E additions, given as two feature files.
No network, no device, no upload. Everything is written under --out.
"""
import argparse, contextlib, csv, hashlib, io, json, os, random, re, sys, time
from pathlib import Path


def sha(f):
    with open(f, 'rb') as h:
        return hashlib.file_digest(h, 'sha256').hexdigest()


def dump(f, x):
    Path(f).write_text(json.dumps(x, indent=2), 'utf8')


def canon(t):
    return re.sub('[^a-z]', '', t.lower())


def words_of(t):
    return re.findall("[a-z']+", t.lower().replace('\u2019', "'"))


def epoch_order(rng, weights):
    """Efraimidis-Spirakis weighted sampling without replacement: one deterministic permutation."""
    keys = [(rng.random() ** (1.0 / w), i) for i, w in enumerate(weights)]
    keys.sort(key=lambda kv: (-kv[0], kv[1]))
    return [i for _, i in keys]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bundle', required=True, help='directory with the frozen 091 code, model and tokenizer')
    ap.add_argument('--base-labels', required=True)
    ap.add_argument('--base-features', required=True)
    ap.add_argument('--add-labels', required=True)
    ap.add_argument('--add-features', required=True)
    ap.add_argument('--base-meta', nargs=2, required=True, help='091 new.csv old.csv, pool order')
    ap.add_argument('--add-meta', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--name', required=True)
    ap.add_argument('--scope', choices=['head', 'last2', 'both'], required=True)
    ap.add_argument('--arm', choices=['clean', 'aug'], default='aug')
    ap.add_argument('--seed', type=int, default=9101)
    ap.add_argument('--steps', type=int, default=160)
    ap.add_argument('--batch', type=int, default=16)
    ap.add_argument('--lr', type=float, default=7e-5)
    ap.add_argument('--head-lr', type=float, default=1.2e-3)
    ap.add_argument('--kd', type=float, default=0.6)
    ap.add_argument('--threads', type=int, default=4)
    ap.add_argument('--save-every', type=int, default=40)
    ap.add_argument('--max-seconds', type=float, default=0.0, help='0 disables the wall-clock guard')
    ap.add_argument('--resume', action='store_true')
    ap.add_argument('--deps', nargs='*', default=[], help='extra site-package directories (numpy, sentencepiece, soundfile)')
    a = ap.parse_args()

    bundle = Path(a.bundle).resolve()
    out = Path(a.out).resolve()
    if not a.resume and out.exists():
        raise SystemExit('output exists; use --resume to continue')
    out.mkdir(parents=True, exist_ok=True)
    paths = {k: str(Path(v).resolve()) for k, v in
             dict(base_labels=a.base_labels, base_features=a.base_features, add_labels=a.add_labels,
                  add_features=a.add_features, add_meta=a.add_meta).items()}
    base_meta_paths = [str(Path(p).resolve()) for p in a.base_meta]
    # sentencepiece cannot open a non-ASCII path on this host; run from the bundle directory.
    os.chdir(bundle)
    sys.path[:0] = [str(bundle)] + [str(Path(d).resolve()) for d in a.deps]
    import numpy as np
    import torch
    import sentencepiece as spm
    from torch.nn import functional as F
    torch.set_num_threads(a.threads)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    from train_nemo_stream import SModel, ctc_greedy
    from tnm_read import read_tnm
    from quant_ops import fq_weight
    import export_nemo

    sp = spm.SentencePieceProcessor()
    sp.LoadFromSerializedProto((bundle / 'tokenizer.model').read_bytes())
    source = bundle / 'oido_v2a.tnm'
    assert sha(source) == '401db1f5e7789cef76c2953c108778539eb668aef9524e82bff7ea3e265c07ef'
    assert sha(bundle / 'tokenizer.model') == 'd9b04033136c5d0413047fe94d2f0ab6cb088d292014bb076ee1700bdac545a9'

    def model():
        m, h, mu, std, pieces = read_tnm(source)
        assert [h[k] for k in ['bits', 'flags', 'chunk', 'left', 'stack', 'vocab', 'layers', 'conv_ch']] == [4, 3, 8, 64, 2, 1024, 16, 64]
        assert pieces == ['' if sp.is_unknown(i) or sp.is_control(i) else sp.id_to_piece(i).replace('\u2581', ' ') for i in range(sp.get_piece_size())]
        assert mu.shape == std.shape == (80,) and torch.isfinite(mu).all() and torch.isfinite(std).all() and std.min() > 0
        return m, h, mu, std, pieces

    def emit(m, mu, std, outdir, step):
        folder = outdir / 'ctc_only'
        folder.mkdir(exist_ok=True)
        torch.save({}, folder / 'state_dict_plain.pt')
        f = outdir / 'train.pt'
        torch.save(dict(cfg=m.cfg, model=m.state_dict(), norm_mean=mu, norm_std=std, step=step, stream=True, chunk=16, left=64), f)
        with contextlib.redirect_stdout(io.StringIO()):
            export_nemo.export(str(folder), str(outdir / 'emit.tnm'), 4, str(f), 'tokenizer.model', 8, 64)
        return np.fromfile(outdir / 'emit.tnm', 'u1')

    def check_labels(name, labels, frames):
        offset = 0
        for t, w, clean, aug in labels:
            assert w in (1, 2, 3) and min(t) > 0 and max(t) < 1024
            for i, n in (clean, aug):
                assert i == offset and not frames[i + n - 1].any()
                assert (n + 7) // 8 >= len(t) + sum(x == y for x, y in zip(t, t[1:]))
                offset += n
        assert offset == len(frames), name
        return offset

    base_labels = json.loads(Path(paths['base_labels']).read_bytes())
    add_labels = json.loads(Path(paths['add_labels']).read_bytes())
    base_frames = np.memmap(paths['base_features'], dtype='<f2', mode='r').reshape(-1, 80)
    add_frames = np.memmap(paths['add_features'], dtype='<f2', mode='r').reshape(-1, 80)
    check_labels('base', base_labels, base_frames)
    check_labels('add', add_labels, add_frames)
    nb = len(base_labels)
    xs = [tuple(v) + (0,) for v in base_labels] + [tuple(v) + (1,) for v in add_labels]
    assert nb == 14795 and len(add_labels) > 0

    meta = []
    for p in base_meta_paths:
        with open(p, encoding='utf-8-sig', newline='') as f:
            for r in csv.DictReader(f):
                meta.append((r['speaker'], r['text'], 0))
    with open(paths['add_meta'], encoding='utf-8-sig', newline='') as f:
        for r in csv.DictReader(f):
            meta.append((r['speaker'], r['text'], 1))
    assert len(meta) == len(xs), (len(meta), len(xs))

    rng = random.Random(a.seed)
    torch.manual_seed(a.seed)
    m, h, mu, std, pieces = model()
    stock = np.fromfile(source, 'u1')
    rt = emit(m, mu, std, out, 0)
    assert len(stock) == len(rt) and np.array_equal(stock[:64], rt[:64])
    reread, *_ = read_tnm(out / 'emit.tnm')
    repack_err = max(float((v - reread.state_dict()[k]).abs().max()) for k, v in m.state_dict().items())
    assert repack_err < 1e-5
    print('repack changed bytes', int((rt != stock).sum()), 'max delta', repack_err, flush=True)

    m.requires_grad_(False)
    if a.scope in ('head', 'both'):
        m.head.requires_grad_(True)
    if a.scope in ('last2', 'both'):
        for layer in m.layers[-2:]:
            for n, p in layer.named_parameters():
                if n.startswith('norm_') or n.startswith('dw.'):
                    p.requires_grad_(True)
    net = SModel(m, 4).train()
    tt = SModel(model()[0].requires_grad_(False), 4).eval() if a.kd else None
    trainable = {k: v for k, v in m.named_parameters() if v.requires_grad}
    groups = [dict(params=[p for k, p in trainable.items() if k != 'head.weight'], lr=a.lr)]
    if 'head.weight' in trainable:
        groups.append(dict(params=[m.head.weight], lr=a.head_lr))
    else:
        groups = [dict(params=[p for k, p in trainable.items() if k != 'head.weight'], lr=a.lr)]
    opt = torch.optim.AdamW(groups, lr=a.lr, weight_decay=0., foreach=False)

    wt = [v[1] for v in xs]
    aug_rng = random.Random(a.seed + 1)
    log = []
    start = 0
    resume_file = out / 'resume.pt'
    if a.resume and resume_file.is_file():
        st = torch.load(resume_file, map_location='cpu', weights_only=False)
        m.load_state_dict(st['model'])
        opt.load_state_dict(st['opt'])
        rng.setstate(st['rng'])
        aug_rng.setstate(st['aug_rng'])
        torch.set_rng_state(st['torch_rng'])
        log = st['log']
        start = st['step']
        order = st['order']
        cursor = st['cursor']
        print('resumed at step', start, flush=True)
    else:
        order = epoch_order(rng, wt)
        cursor = 0

    t_start = time.time()
    status = 'complete'
    for i in range(start, a.steps):
        if cursor + a.batch > len(order):
            order = epoch_order(rng, wt)
            cursor = 0
        batch = order[cursor:cursor + a.batch]
        cursor += a.batch
        ts, feat, augment = [], [], []
        for j in batch:
            t, _, clean, aug, src = xs[j]
            augmented = a.arm == 'aug' and aug_rng.random() < .5
            off, n = aug if augmented else clean
            frames = add_frames if src else base_frames
            feat.append(torch.from_numpy(np.asarray(frames[off:off + n]).astype(np.float32)))
            ts.append(t)
            augment.append(augmented)
        x = torch.nn.utils.rnn.pad_sequence(feat, batch_first=True)
        lengths = torch.tensor([len(f) for f in feat])
        targets = torch.tensor([k for t in ts for k in t])
        tl = torch.tensor(list(map(len, ts)))
        opt.zero_grad(set_to_none=True)
        z, n = net(x, lengths, 16, 64)
        assert torch.equal(n, (lengths + 7) // 8)
        ctc = F.ctc_loss(z.log_softmax(-1).transpose(0, 1), targets, n, tl, blank=1024, reduction='sum') / tl.sum()
        kd = torch.zeros(())
        if tt is not None:
            with torch.no_grad():
                zz, _ = tt(x, lengths, 16, 64)
            mask = torch.arange(z.shape[1])[None] < n[:, None]
            kd = F.kl_div((z[mask] / 2).log_softmax(-1), (zz[mask] / 2).softmax(-1), reduction='batchmean') * 4
        loss = ctc + a.kd * kd
        assert torch.isfinite(loss)
        loss.backward()
        gn = torch.nn.utils.clip_grad_norm_(list(trainable.values()), 1., error_if_nonfinite=True)
        opt.step()
        log.append(dict(step=i + 1, ctc=ctc.item(), kd=kd.item(), grad=float(gn), indices=list(batch),
                        augment=augment, greedy=[sp.decode(ctc_greedy(v, int(k), 1024)) for v, k in zip(z.detach(), n)]))
        if (i + 1) % 20 == 0 or i < 3:
            print(i + 1, round(ctc.item(), 4), round(kd.item(), 4), round(float(gn), 3), flush=True)
        if a.save_every and (i + 1) % a.save_every == 0:
            torch.save(dict(step=i + 1, model=m.state_dict(), opt=opt.state_dict(), rng=rng.getstate(),
                            aug_rng=aug_rng.getstate(), torch_rng=torch.get_rng_state(), log=log,
                            order=order, cursor=cursor), resume_file)
        if a.max_seconds and time.time() - t_start > a.max_seconds:
            status = 'timeout'
            torch.save(dict(step=i + 1, model=m.state_dict(), opt=opt.state_dict(), rng=rng.getstate(),
                            aug_rng=aug_rng.getstate(), torch_rng=torch.get_rng_state(), log=log,
                            order=order, cursor=cursor), resume_file)
            print('wall-clock guard hit at step', i + 1, flush=True)
            break

    steps_done = len(log)
    idx = sorted({i for r in log for i in r['indices']})
    spk = {meta[i][0] for i in idx}
    texts = {canon(meta[i][1]) for i in idx}
    wset = set()
    for i in idx:
        wset.update(words_of(meta[i][1]))
    coverage = dict(draws=sum(len(r['indices']) for r in log), distinct_clips=len(idx),
                    repeats=sum(len(r['indices']) for r in log) - len(idx),
                    distinct_speakers=len(spk), distinct_sentences=len(texts), distinct_word_types=len(wset),
                    from_base=sum(1 for i in idx if meta[i][2] == 0), from_add=sum(1 for i in idx if meta[i][2] == 1),
                    augmented_clips=sum(sum(r['augment']) for r in log))

    m.cpu()
    q1 = emit(m, mu.cpu(), std.cpu(), out, steps_done)
    mask = rt != q1
    assert mask.any() and not mask[:64].any()
    path = out / 'trial.tnm'
    np.where(mask, q1, stock).tofile(path)
    check, h2, a2, b2, p2 = read_tnm(path)
    assert h2 == h and torch.equal(a2, mu.cpu()) and torch.equal(b2, std.cpu()) and pieces == p2
    before = model()[0].state_dict()
    after = check.state_dict()
    changed = [k for k, v in before.items() if not torch.equal(v, after[k])]
    assert set(changed) <= set(trainable), sorted(set(changed) - set(trainable))
    if a.scope in ('head', 'both'):
        assert 'head.bias' in changed
    if a.scope in ('last2', 'both'):
        assert any(k.startswith('layers.') for k in changed)
    for k, v in trainable.items():
        want = fq_weight(v.detach(), 8) if k == 'head.weight' else v.detach()
        assert torch.allclose(after[k], want, atol=1e-6, rtol=1e-5), k
    unchanged = [k for k in before if k not in set(changed)]
    meta_out = dict(
        name=a.name, scope=a.scope, arm=a.arm, seed=a.seed, steps=steps_done, steps_requested=a.steps,
        batch=a.batch, lr=a.lr, head_lr=a.head_lr, kd=a.kd, threads=a.threads, status=status,
        header=h, source=sha(source), repacked_changed=int((rt != stock).sum()), max_repack_delta=repack_err,
        trainable=list(trainable), parameters=sum(p.numel() for p in trainable.values()),
        total=sum(p.numel() for p in m.parameters()),
        unchanged_keys=len(unchanged), changed=changed,
        head_weight_prequant_changed=int((before['head.weight'] != m.head.weight.detach()).sum()),
        head_weight_quant_changed=int((before['head.weight'] != after['head.weight']).sum()),
        trial=sha(path), bytes_changed=int((stock != np.fromfile(path, 'u1')).sum()),
        checkpoint=sha(out / 'train.pt'), torch=torch.__version__,
        inputs=dict(base_labels=paths['base_labels'], base_features=paths['base_features'],
                    add_labels=paths['add_labels'], add_features=paths['add_features'],
                    add_meta=paths['add_meta'], base_meta=base_meta_paths,
                    base_labels_sha=sha(paths['base_labels']), base_features_sha=sha(paths['base_features']),
                    add_labels_sha=sha(paths['add_labels']), add_features_sha=sha(paths['add_features'])),
        pool=dict(base_clips=nb, add_clips=len(add_labels), total=len(xs)),
        sampling='weighted without replacement per epoch (Efraimidis-Spirakis), locked by seed',
        coverage=coverage, seconds=round(time.time() - t_start, 1), log=log)
    dump(out / 'receipt.json', meta_out)
    print('passed', a.name, meta_out['parameters'], meta_out['bytes_changed'], meta_out['trial'], flush=True)
    print('coverage', json.dumps(coverage), flush=True)
    if status != 'complete':
        raise SystemExit(3)


if __name__ == '__main__':
    main()
