# -*- coding: utf-8 -*-
"""E/093 final speaker-first split and export builder. Writes only inside E/."""
import sys, os, re, csv, ast, json, shutil, hashlib, collections, glob
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C
import rules92 as R
import qc_local as Q

D0 = C.D0
EXPORT = C.EXPORT
HOLDOUT = os.path.join(C.E, 'holdout')
MANIFEST_FIELDS = ['path','sha','speaker','text','raw','origin','source','license','tags','words','tokens','unseen091','new_id','pcm','samples','rms','rule','role','offset','rank']
CHOSEN = [('1','13'),('1','20'),('1','57'),('2','8'),('2','17'),('2','45'),('2','48'),('2','49'),('2','57'),('2','58'),('2','70')]

held, block, aud, prev, people_hist = C.get_locks(); C.reset_temp()
qtexts = {C.canon(r['question']) for r in C.rows(os.path.join(D0, '092', 'content', 'combined.csv'))}
q91 = os.path.join(D0, '091', 'content', 'combined.csv')
if os.path.exists(q91):
    qtexts |= {C.canon(r['question']) for r in C.rows(q91)}
man92 = C.rows(os.path.join(D0, '092', 'short', 'manifest.csv'))
m92txt = {C.canon(r['text']) for r in man92}; m92sha = {r['sha'] for r in man92}; m92pcm = {r['pcm'] for r in man92}
m92spk = {r['speaker'] for r in man92}
Y = os.path.join(D0, '091', 'asr')
oldnew = C.rows(os.path.join(Y, 'old.csv')) + C.rows(os.path.join(Y, 'new.csv'))
oldtxt = {C.canon(r['text']) for r in oldnew}; oldsha = {r['sha'] for r in oldnew}; oldpcm = {r['pcm'] for r in oldnew}
ev91 = C.read_json(os.path.join(Y, 'eval.json'))['samples']
evpcms = {r['pcm'] for r in ev91}; evtxt = {C.canon(r['ref']) for r in ev91}; evspk = set()
for pool in ('ext', 'dev'):
    for mode in ('normal', 'weak_noise'):
        for line in open(os.path.join(D0, '090', 'asr', f'pairs_{pool}_{mode}.jsonl'), encoding='utf-8'):
            if line.strip():
                z = json.loads(line); evpcms.add(z['pcm']); evtxt.add(C.canon(z['ref'])); evspk.add(z['speaker'])

# exact 092 final bad2 (the historical helper split('|') is fixed in rules92.py too)
tree = ast.parse(open(os.path.join(D0, '092', 'short', 'final.py'), encoding='utf-8').read())
BAD2 = set()
for n in tree.body:
    if isinstance(n, ast.Assign):
        for t in n.targets:
            if isinstance(t, ast.Name) and t.id == 'bad2':
                call = n.value.args[0]; s = call.func.value.value; sep = call.args[0].value if call.args else None
                BAD2 = set(s.split(sep)) if sep else set(s.split())
assert len(BAD2) == 82 and len(R.UNSAFE) == 197, (len(BAD2), len(R.UNSAFE))

def post_reason(r):
    t = r['text']; ws = t.split(); s = set(ws)
    if t in BAD2: return 'bad2_092_final'
    if s & R.UNSAFE: return 'unsafe_092_final'
    if len(ws) == 2 and ws[1] in ('is','was','would','can','could',"won't","isn't",'here','must',"couldn't",'it','his','there'): return 'final_short'
    if re.search(r"\b[a-z]\b", t.replace("n't", 'nt').replace("'s", 's').replace("'m", 'm')) and any(len(x) == 1 and x not in ('a', 'i') for x in ws): return 'final_single'
    if re.search(r"^('s|twas|tis|thee|thou|oh how|truly|without)\b", t): return 'final_prefix'
    if not R.sentence_basic(r['raw'], set()): return 'sentence_basic'
    if s & R.EXCLUDE: return 'exclude'
    if s - R.LEX: return 'lex'
    if 'miss' in ws and (re.search(r',\s*miss\b', r['raw'].lower()) or ws[-1] == 'miss'): return 'vocative_miss'
    return None

old = C.rows(os.path.join(C.WORK, 'filtered_split.csv'))
new = C.rows(os.path.join(C.WORK, 'new_candidates.csv'))
assert all(r['src'] == '092_extra' for r in old) and all(r['src'] == 'libnew' for r in new)
cand = old + new
keep = []; drops = []
for r in cand:
    why = post_reason(r)
    if why: drops.append((r, why))
    else: keep.append(dict(r))
drop_cnt = collections.Counter(w for _, w in drops)
print('candidates', len(cand), 'kept', len(keep), 'post drops', dict(drop_cnt), flush=True)
assert drop_cnt == collections.Counter({'bad2_092_final': 60, 'vocative_miss': 1}), drop_cnt

sp = C.get_sp()
for r in keep:
    r['unseen091'] = int(r['speaker'] not in prev)
    r['new_id'] = int(r['speaker'] not in people_hist)
    t = r['text']; ws = t.split()
    assert 2 <= len(ws) <= 5 and int(r['words']) == len(ws), (r['path'], t)
    assert C.norm(r['raw']) == t, (r['path'], r['raw'], t)
    toks = [int(x) for x in r['tokens'].split()]
    assert toks and min(toks) > 0 and max(toks) < 1024 and sp.decode(toks) == t, (r['path'], t)
    # full lock re-check
    assert r['speaker'] not in held['speaker']
    assert C.sha_bytes(r['speaker'].encode())[:10] not in evspk
    assert r['sha'] not in held['sha'] and r['sha'] not in oldsha and r['sha'] not in m92sha
    assert r['pcm'] not in held['pcm'] and r['pcm'] not in oldpcm and r['pcm'] not in m92pcm and r['pcm'] not in evpcms
    cs = C.canon(t)
    assert cs not in held['text'] and cs not in oldtxt and cs not in m92txt and cs not in qtexts and cs not in evtxt
assert len({r['sha'] for r in keep}) == len(keep)
assert len({r['pcm'] for r in keep}) == len(keep)
assert len({C.canon(r['text']) for r in keep}) == len(keep)
print('lock/token checks passed', len(keep), flush=True)

# deterministic speaker-first split: blind only from speakers unseen in 091, new vs history and not in 092 manifest
by_spk = collections.defaultdict(list)
for r in keep: by_spk[r['speaker']].append(r)
all_spk = sorted(by_spk)
eligible = [s for s in all_spk if all(r['unseen091'] == 1 and r['new_id'] == 1 for r in by_spk[s]) and s not in m92spk]
order = sorted(eligible, key=lambda s: C.sha_bytes(('E093blind|' + s).encode()))
target_n = round(0.12 * len(keep)); target_sp = round(0.12 * len(all_spk))
blind = set(); bn = 0
for s in order:
    if bn >= target_n and len(blind) >= target_sp:
        break
    blind.add(s); bn += len(by_spk[s])
train_spk = [s for s in all_spk if s not in blind]
assert not (set(train_spk) & blind)
assert len(keep) - bn >= 1000 and len(train_spk) >= 100, (len(keep) - bn, len(train_spk))
print('split: train n', len(keep) - bn, 'spk', len(train_spk), '| blind n', bn, 'spk', len(blind), flush=True)

keep.sort(key=lambda r: (r['source'], r['origin'], r['speaker'], r['path']))
for r in keep:
    r['role'] = 'blind' if r['speaker'] in blind else 'train'

# clean only inside E/export and E/holdout
for d in (EXPORT, HOLDOUT):
    assert os.path.commonpath([os.path.abspath(d), os.path.abspath(C.E)]) == os.path.abspath(C.E)
    if os.path.exists(d): shutil.rmtree(d)
    os.makedirs(os.path.join(d, 'audio'))
C.reset_temp()

def decode_row(r):
    if r['src'] == 'libnew':
        p = os.path.join(C.AUDIO_DIR, r['path'])
        b = open(p, 'rb').read()
        y = Q.pcm_libritts(b)
    elif r['src'] == '092_extra':
        p = os.path.join(D0, '092', 'short', 'audio', r['path'])
        b = open(p, 'rb').read()
        if p.lower().endswith('.wav'): y = Q.pcm_libritts(b)
        elif p.lower().endswith('.flac'): y = Q.pcm_vctk(b)
        else: raise ValueError(p)
    else:
        raise ValueError(r['src'])
    return b, y

written = {}
for role, outdir in (('train', EXPORT), ('blind', HOLDOUT)):
    rows = [r for r in keep if r['role'] == role]
    out_rows = []
    offset = 0
    with open(os.path.join(outdir, 'short.pcm'), 'wb') as fout:
        for rank, r in enumerate(rows):
            b, y = decode_row(r)
            assert C.sha_bytes(b) == r['sha'], r['path']
            pcmb = y.tobytes()
            assert len(y) == int(r['samples']) and C.sha_bytes(pcmb) == r['pcm'], r['path']
            p = r['path']; assert os.path.basename(p) == p
            dst = os.path.join(outdir, 'audio', p)
            if os.path.exists(dst): raise RuntimeError('duplicate audio name ' + p)
            with open(dst, 'wb') as fa: fa.write(b)
            assert C.sha_bytes(open(dst, 'rb').read()) == r['sha']
            fout.write(pcmb)
            row = dict(
                path=p, sha=r['sha'], speaker=r['speaker'], text=r['text'], raw=r['raw'],
                origin=r['origin'], source=r['source'], license=r['license'], tags=r['tags'],
                words=str(len(r['text'].split())), tokens=r['tokens'], unseen091=str(r['unseen091']),
                new_id=str(r['new_id']), pcm=r['pcm'], samples=str(len(y)), rms=str(r['rms']),
                rule=r['rule'], role=role, offset=str(offset), rank=str(rank))
            out_rows.append(row)
            offset += len(pcmb)
    C.save_csv(os.path.join(outdir, 'manifest.csv'), out_rows, MANIFEST_FIELDS)
    written[role] = (rows, out_rows, offset)
    print('wrote', role, len(rows), 'bytes', offset, flush=True)
train_rows, train_out, train_bytes = written['train']
blind_rows, blind_out, blind_bytes = written['blind']

# summary stats
def stats(rows):
    speakers = {r['speaker'] for r in rows}
    return dict(
        n=len(rows), speakers=len(speakers), minutes=round(sum(float(r['samples']) for r in rows) / 960000, 4),
        words=dict(collections.Counter(r['words'] for r in rows)),
        sources=dict(collections.Counter(r['source'] for r in rows)),
        tags=dict(collections.Counter(k for r in rows for k in r['tags'].split())),
        new_id_speakers=len({r['speaker'] for r in rows if r['new_id'] == 1}),
        new_id_utterances=sum(1 for r in rows if r['new_id'] == 1),
        unseen091_speakers=len({r['speaker'] for r in rows if r['unseen091'] == 1}),
        unseen091_utterances=sum(1 for r in rows if r['unseen091'] == 1),
        in092_speakers=len({r['speaker'] for r in rows} & m92spk),
        not92_speakers=len({r['speaker'] for r in rows} - m92spk),
        max_per_speaker=max(collections.Counter(r['speaker'] for r in rows).values()),
        distinct_text=len({C.canon(r['text']) for r in rows}),
    )

WORD_GROUPS = [
    ('priority', 'happy'), ('priority', 'mad'), ('priority', 'sad'), ('priority', 'miss'), ('priority', 'hungry'), ('priority', 'not'),
    ('negation', 'no'), ('negation', 'never'), ('negation', "don't"), ('negation', "didn't"), ('negation', "can't"), ('negation', "won't"),
    ('negation', "isn't"), ('negation', "aren't"), ('negation', "wasn't"), ('negation', "weren't"), ('negation', "couldn't"),
    ('negation', "wouldn't"), ('negation', "shouldn't"), ('negation', "haven't"), ('negation', "hasn't"),
    ('negation', 'nothing'), ('negation', 'nobody'), ('negation', 'none'), ('negation', 'neither'), ('negation', 'without'),
    ('correction', 'instead'), ('correction', 'actually'), ('correction', 'wait'), ('correction', 'rather'), ('correction', 'sorry'),
    ('correction', 'i mean'),
    ('life', 'game'), ('life', 'paper'), ('life', 'class'), ('life', 'food'), ('life', 'toy'), ('life', 'school'), ('life', 'teacher'),
    ('life', 'book'), ('life', 'play'), ('life', 'friend'), ('life', 'friends'),
    ('emotion', 'angry'), ('emotion', 'tired'), ('emotion', 'afraid'), ('emotion', 'scared'), ('emotion', 'lonely'),
    ('emotion', 'worried'), ('emotion', 'nervous'), ('emotion', 'glad'), ('emotion', 'excited'), ('emotion', 'bored'),
]

def has_term(text, term):
    if ' ' in term:
        return (' ' + text + ' ').find(' ' + term + ' ') >= 0
    return term in text.split()

wg_rows = []
for group, term in WORD_GROUPS:
    def count(rows):
        hit = [r for r in rows if has_term(r['text'], term)]
        return len(hit), len({r['speaker'] for r in hit})
    en, esp = count(train_out); bn_, bsp = count(blind_out); cn, csp = count(keep)
    if en == 0: status = 'gap_zero'
    elif esp <= 3: status = 'limited_1_3_speakers'
    else: status = 'covered'
    if term == 'miss':
        note = '已排除称呼语 Dinner at seven, Miss.；仅保留动词/词形候选，语义与自然度仍需复查，未逐条听审'
    elif en == 0:
        note = '导出训练集中无该词命中（缺口）'
    elif esp <= 3:
        note = '导出仅少量说话人命中，不能视为充分覆盖；词形命中不等于语义一致'
    elif group == 'negation' or term == 'not':
        note = '词形命中；否定标签由文本规则估计，未逐条听审或验证语义'
    elif group == 'correction':
        note = '词形/短语命中；改口语义未逐条听审验证'
    elif group == 'emotion':
        note = '词形命中；情绪标签由文本规则估计，未逐条听审'
    else:
        note = '词形命中；生活主题语义未逐条听审验证'
    wg_rows.append(dict(word=term, group=group, export_utterances=en, export_speakers=esp,
                        blind_utterances=bn_, blind_speakers=bsp,
                        candidates_utterances=cn, candidates_speakers=csp,
                        status=status, note=note))
C.save_csv(os.path.join(EXPORT, 'word_gap.csv'), wg_rows, ['word','group','export_utterances','export_speakers','blind_utterances','blind_speakers','candidates_utterances','candidates_speakers','status','note'])

# excluded.csv
ex_fields = ['stage','scope','source','dataset_split','shard','path','speaker','raw','text','reason','count','note']
ex_rows = []
def exrow(stage, scope, source, dataset_split, shard, path, speaker, raw, text, reason, count, note):
    ex_rows.append(dict(stage=stage, scope=scope, source=source, dataset_split=dataset_split, shard=shard,
                        path=path, speaker=speaker, raw=raw, text=text, reason=reason, count=count, note=note))
for r in C.rows(os.path.join(C.WORK, 'new_excluded.csv')):
    exrow('new_shard_qc', 'individual', 'LibriTTS-R', ('train.clean.360' if str(r['split']) == '1' else 'train.other.500'),
          r['shard'], r['path'], r['speaker'], r['raw'], r['text'], r['reason'], 1, '')
for r, why in drops:
    exrow('post_filter', 'individual', r['source'], '', r['origin'], r['path'], r['speaker'], r['raw'], r['text'], why, 1,
          ('092最终人工排除表 bad2' if why == 'bad2_092_final' else '称呼语 Miss，非动词 miss'))
qclocal = C.rows(os.path.join(C.WORK, 'qc_local.csv'))
n085 = 0; n092extra = 0
for r in qclocal:
    if r['src'] == '085':
        assert r['sha'] in held['sha'], r['path']
        exrow('locks', 'individual', '085', '', r.get('origin', ''), r['path'], r['speaker'], r['raw'], r['text'], 'held_or_used_sha', 1,
              '085 inventory 6225 全部在历史 held sha；本表仅列 qc_local 中 1960 条通过音频初检项')
        n085 += 1
    else:
        n092extra += 1
assert n085 == 1960 and n092extra == 533, (n085, n092extra)
qsum = C.read_json(os.path.join(C.WORK, 'qc_local_summary.json'))
for why, cnt in qsum['reasons'].items():
    if why != 'pass':
        exrow('qc_audio_summary', 'summary', '092_extra', '', '', '', '', '', '', why, cnt,
              'QC 失败聚合计数（逐条明细未保留，来源 qc_local_summary.json）')
exrow('not_fetched_summary', 'summary', 'VCTK_datashare_range', '', 'VCTK', '', '', '', '', 'not_fetched_slow_single_stream_budget',
      len(C.rows(os.path.join(C.WORK, 'vctk_text_candidates.csv'))), '069 本地缓存无对应新 ID；datashare Range 约 6.5–23 KB/s，本轮未下载新 FLAC；仅文本候选')
exrow('not_fetched_summary', 'summary', 'OpenSLR_SLR83', '', 'SLR83', '', '', '', '', 'not_fetched_metadata_only',
      len(C.rows(os.path.join(C.WORK, 'slr83_text_pass.csv'))), '仅元数据文本初筛 770 条/120 说话人，happy 多为节日问候、miss 多为称谓；未下载音频、未纳入')
exrow('not_fetched_summary', 'summary', 'OpenSLR_SLR70', '', 'SLR70', '', '', '', '', 'not_fetched_metadata_only',
      len(C.rows(os.path.join(C.WORK, 'slr70_text_pass.csv'))), '仅元数据文本初筛；未下载音频、未纳入')
libpass = C.rows(os.path.join(C.WORK, 'lib_unused_e_text_pass.csv'))
exrow('not_fetched_summary', 'summary', 'LibriTTS-R_unused_shards', '', 'all_unused', '', '', '', '', 'not_fetched_budget_priority',
      len(libpass), 'E 文本初筛通过 ' + str(len(libpass)) + ' 条/136 分片/' + str(len({r['speaker'] for r in libpass})) + ' 编号；本轮仅选 11 片（1176 计划候选）下载处理，其余未取音频、未纳入')
exrow('scan_summary', 'summary', '091_asr_audio_orphans', '', '091', '', '', '', '', 'no_E_text_pass', 1555,
      '091/asr/audio 中未列入 old/new 的本地 1555 个孤儿 mp3，经 E 文本规则通过 0 条（全 pool 16006 孤儿中 1411 通过但本地仅 1555 个）')
m39 = C.rows(os.path.join(D0, '039', 'gpu', 'manifest.csv'))
exrow('scan_summary', 'summary', '039_gpu_manifest', '', '039', '', '', '', '', 'no_E_text_pass', len(m39),
      '039/gpu 本地缓存 13070 行 manifest，经锁过滤与 E 文本规则通过 0 条（m39_text_pass.csv 为空）')
C.save_csv(os.path.join(EXPORT, 'excluded.csv'), ex_rows, ex_fields)

# sources.csv
src_fields = ['source_id','category','dataset','origin','url','version_or_revision','path','bytes','sha256','license','license_url','selected_export_utterances','selected_blind_utterances','status','note']
src_rows = []
def srow(**kw):
    d = {k: '' for k in src_fields}; d.update(kw); src_rows.append(d)
exp_origin = collections.Counter(r['origin'] for r in train_out)
blind_origin = collections.Counter(r['origin'] for r in blind_out)
exp_src = collections.Counter(r['source'] for r in train_out)
blind_src = collections.Counter(r['source'] for r in blind_out)

meta = {}
for i, fn in ((1, 'ms_lr_train_clean_360.json'), (2, 'ms_lr_train_other_500.json')):
    z = C.read_json(os.path.join(C.META, fn))
    for f in z['Data']['Files']:
        nm = os.path.basename(f['Path']); sh = str(int(nm.split('-')[-3]))
        meta[(str(i), sh)] = (fn, f)
new_bytes = 0
for (i, sh) in CHOSEN:
    fn, f = meta[(i, sh)]; nm = os.path.basename(f['Path']); origin = f'lib_{i}_{int(sh)}'
    new_bytes += int(f['Size'])
    url = 'https://www.modelscope.cn/datasets/pengzhendong/libritts_r/resolve/master/' + f['Path']
    srow(source_id=origin, category='downloaded_used', dataset='LibriTTS-R', origin=origin, url=url,
         version_or_revision='5cedeb3738fc506db87e2eadcd31c4a99d66cdcb', path=f['Path'], bytes=str(f['Size']), sha256=f['Sha256'],
         license='CC-BY-4.0', license_url='https://creativecommons.org/licenses/by/4.0/',
         selected_export_utterances=str(exp_origin[origin]), selected_blind_utterances=str(blind_origin[origin]),
         status='downloaded_sha256_size_ok',
         note='ModelScope 镜像分片；README/OpenSLR 上游 CC BY 4.0；ModelScope API License 字段写 Apache-2.0 与上游不一致，按上游许可保留署名；仅取本片目录行，24k WAV->16k PCM 为修改')
assert new_bytes == 5948866414, new_bytes

for fp in sorted(glob.glob(os.path.join(D0, '092', 'short', 'lib_*.json'))):
    z = C.read_json(fp); origin = os.path.basename(fp)[:-5]
    srow(source_id=origin, category='local_reuse_092', dataset='LibriTTS-R', origin=origin, url=z.get('url', ''),
         version_or_revision='0d1718db351207d5a493135a62d5ed8cc4733830', path=os.path.basename(z.get('url', '')),
         bytes=str(z.get('total', 0)), sha256=z.get('lfs', ''), license='CC-BY-4.0',
         license_url='https://creativecommons.org/licenses/by/4.0/',
         selected_export_utterances=str(exp_origin[origin]), selected_blind_utterances=str(blind_origin[origin]),
         status='reused_local_092_audio_no_new_download',
         note='复用 092/short/audio 中已有原片；E 本轮未重新下载，字节计入 092 历史批次不计入 E 新增网络账')
for origin in sorted({r['origin'] for r in keep if r['source'] == 'VCTK'} | {'vctk'}):
    srow(source_id=origin, category='local_reuse_092', dataset='VCTK', origin=origin,
         url='https://datashare.ed.ac.uk/handle/10283/3443', version_or_revision='VCTK 0.92 (DOI 10.7488/ds/2645)',
         path='', bytes='0', sha256='', license='CC-BY-4.0', license_url='https://creativecommons.org/licenses/by/4.0/',
         selected_export_utterances=str(exp_origin[origin]), selected_blind_utterances=str(blind_origin[origin]),
         status='reused_local_092_audio_no_new_download',
         note='复用 069/092 已有原片；E 本轮未下载新 VCTK 音频')

meta_json_files = [os.path.join(C.META, f) for f in ('ms_lr_train_clean_360.json', 'ms_lr_train_other_500.json')]
srow(source_id='modelscope_metadata_api', category='metadata', dataset='LibriTTS-R', origin='metadata',
     url='https://www.modelscope.cn/api/v1/datasets/pengzhendong/libritts_r/repo/tree', version_or_revision='5cedeb3738fc506db87e2eadcd31c4a99d66cdcb',
     path='work/meta/ms_lr_train_*.json', bytes=str(sum(os.path.getsize(p) for p in meta_json_files)), sha256='',
     license='See dataset upstream', status='metadata_snapshot',
     note='目录/分片元数据，用于选择 11 个未用分片及校验 Size/SHA256')
srow(source_id='librittsr_license_note', category='license_note', dataset='LibriTTS-R', origin='license',
     url='https://www.openslr.org/141/', version_or_revision='LibriTTS-R (2023)',
     license='CC-BY-4.0 (official OpenSLR/README)', license_url='https://creativecommons.org/licenses/by/4.0/',
     status='license_discrepancy_documented',
     note='ModelScope API License 字段显示 Apache License 2.0，但仓库 README/OpenSLR 官方为 CC BY 4.0；本轮按上游 CC BY 4.0 保存来源、作者、许可与修改记录；未单独核查出版物及各地第三方权利')
srow(source_id='vctk_new_range_probe', category='scanned_not_fetched', dataset='VCTK', origin='vctk_probe',
     url='https://datashare.ed.ac.uk/handle/10283/3443', version_or_revision='VCTK 0.92',
     license='CC-BY-4.0', license_url='https://creativecommons.org/licenses/by/4.0/', status='not_fetched',
     note='文本候选 ' + str(len(C.rows(os.path.join(C.WORK, 'vctk_text_candidates.csv')))) + ' 条；datashare 单路 Range 约 6.5–23 KB/s，069 本地缓存无对应新 ID，未下载新音频、未纳入')
srow(source_id='slr83_metadata_only', category='scanned_not_fetched', dataset='OpenSLR SLR83 (metadata only)',
     origin='slr83', url='https://www.openslr.org/resources/83/', version_or_revision='metadata indexes only',
     path='work/meta/slr83_line_index_all.csv', bytes=str(os.path.getsize(os.path.join(C.META, 'slr83_line_index_all.csv'))),
     license='not_verified_not_adopted', status='not_fetched',
     note='文本初筛 ' + str(len(C.rows(os.path.join(C.WORK, 'slr83_text_pass.csv')))) + ' 条/120 说话人；happy 多为节日问候、miss 多为称谓；未下载音频、未纳入')
srow(source_id='slr70_metadata_only', category='scanned_not_fetched', dataset='OpenSLR SLR70 (metadata only)',
     origin='slr70', url='https://www.openslr.org/resources/70/', version_or_revision='metadata indexes only',
     path='work/meta/slr70_line_index_*.tsv',
     bytes=str(sum(os.path.getsize(os.path.join(C.META, f)) for f in ('slr70_line_index_female.tsv', 'slr70_line_index_male.tsv') if os.path.exists(os.path.join(C.META, f)))),
     license='not_verified_not_adopted', status='not_fetched',
     note='文本初筛 ' + str(len(C.rows(os.path.join(C.WORK, 'slr70_text_pass.csv')))) + ' 条/24 说话人；未下载音频、未纳入')
srow(source_id='librittsr_unused_shards', category='scanned_not_fetched', dataset='LibriTTS-R', origin='unused_shards',
     url='https://www.modelscope.cn/datasets/pengzhendong/libritts_r', version_or_revision='5cedeb3738fc506db87e2eadcd31c4a99d66cdcb',
     license='CC-BY-4.0', license_url='https://creativecommons.org/licenses/by/4.0/', status='not_fetched',
     note='E 文本初筛 ' + str(len(libpass)) + ' 条/136 分片/' + str(len({r['speaker'] for r in libpass})) + ' 说话人；本轮预算内只下载 11 片（约 5.54 GiB），其余未取音频、未纳入')
srow(source_id='091_and_local_scans', category='scanned_local', dataset='091/039/085 local caches', origin='local_scan',
     url='', version_or_revision='local only', license='n/a', status='rejected_or_held',
     note='091/asr/audio 1555 个孤儿 mp3 -> E 文本规则 0；039/gpu manifest 13070 -> 0；085 6225 条 inventory 全部在历史 held sha -> 不可用；仅本地读取，无新增下载')
meta_bytes = sum(os.path.getsize(os.path.join(dp, f)) for dp, dn, fs in os.walk(C.META) for f in fs)
html_path = os.path.join(C.WORK, 'openslr_resources.html')
html_bytes = os.path.getsize(html_path) if os.path.exists(html_path) else 0
total_accounted = new_bytes + meta_bytes + html_bytes
LIMIT = 6 * 1024 ** 3
assert total_accounted < LIMIT, total_accounted
srow(source_id='saved_metadata_snapshots', category='accounting', dataset='E/work/meta + openslr html', origin='metadata',
     path='work/meta/ + work/openslr_resources.html', bytes=str(meta_bytes + html_bytes), sha256='',
     license='n/a', status='saved_accounted',
     note='work/meta 全部落盘快照 ' + str(meta_bytes) + ' B + openslr_resources.html ' + str(html_bytes) + ' B；不含未落盘的小型探测响应/HTTP 头')
srow(source_id='new_network_recorded_total', category='accounting', dataset='E new network recorded', origin='total',
     path='work/libsrc/ 11 shards + metadata', bytes=str(total_accounted), sha256='',
     license='n/a', status='recorded_below_6GiB',
     note='11 分片 ' + str(new_bytes) + ' B + 落盘元数据 ' + str(meta_bytes + html_bytes) + ' B = ' + str(total_accounted) + ' B < 6 GiB ' + str(LIMIT) + ' B；未落盘小探针请求未逐字节计量，不宣称精确总传输量；旧 092/VCTK 本地复用不计入 E 新增')
C.save_csv(os.path.join(EXPORT, 'sources.csv'), src_rows, src_fields)

summary = dict(
    total_candidates=len(cand), postfilter_drops=dict(drop_cnt),
    export=stats(train_rows), blind=stats(blind_rows),
    blind_speakers=sorted(blind), split_rule={'hash':'sha256("E093blind|"+speaker) hex asc','eligible':'unseen091=1 and new_id=1 and not in 092 manifest speakers','target':'12% of utterances and 12% of speakers'},
    export_byte_count=train_bytes, blind_byte_count=blind_bytes,
    word_gap=wg_rows,
    network=dict(new_shards_bytes=new_bytes, meta_bytes=meta_bytes, html_bytes=html_bytes, recorded_total=total_accounted, limit_6gib=LIMIT),
    excluded_rows=len(ex_rows), sources_rows=len(src_rows),
    held_counts={k: len(v) for k, v in held.items()},
    license_note='LibriTTS-R: ModelScope API says Apache-2.0, README/OpenSLR upstream CC-BY-4.0; using upstream CC BY 4.0 with attribution and modification record.',
)
C.dump_json(os.path.join(C.WORK, 'build_summary.json'), summary)
print(json.dumps({'export': summary['export'], 'blind': summary['blind'], 'network': summary['network']}, ensure_ascii=False, indent=2), flush=True)
