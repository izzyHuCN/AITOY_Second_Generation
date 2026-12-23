# -*- coding: utf-8 -*-
import sys, os, io, json, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, r'C:\AITOY_NEW\Second_Generation\transition-20261208\en-asr-target\specialized-asr\core-rebuild\真人定向采集\039\gpu\libs')
import urllib.request
import pyarrow.parquet as pq
class RangeFile(io.RawIOBase):
    def __init__(self, url):
        self.url = url; self.pos = 0; self.total = None; self.net = 0; self.calls = 0; self.final = None
        self._fetch(0, 0)
    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.pos
    def _fetch(self, start, end):
        req = urllib.request.Request(self.final or self.url, headers={'Range': f'bytes={start}-{end}', 'User-Agent': 'AITOY-Research-E093/1.0'})
        with urllib.request.urlopen(req, timeout=60) as u:
            if self.final is None: self.final = u.geturl()
            cr = u.getheader('Content-Range')
            if not cr or not cr.startswith('bytes '): raise IOError(('no content-range', cr, u.status))
            rng, total = cr[6:].split('/'); a, b = rng.split('-'); total = int(total); a = int(a); b = int(b)
            self.total = total
            if u.status != 206 or a != start or b != end: raise IOError(('bad range', u.status, cr, start, end))
            data = u.read(end - start + 1)
            if len(data) != end - start + 1: raise IOError(('short', len(data)))
            self.net += len(data); self.calls += 1
            return data
    def read(self, n=-1):
        if n == -1 or self.pos + n > self.total: n = self.total - self.pos
        if n <= 0: return b''
        data = self._fetch(self.pos, self.pos + n - 1); self.pos += len(data); return data
    def seek(self, off, whence=0):
        if whence == 0: p = off
        elif whence == 1: p = self.pos + off
        elif whence == 2: p = self.total + off
        else: raise ValueError(whence)
        self.pos = p; return p
def main():
    url = 'https://www.modelscope.cn/datasets/pengzhendong/libritts_r/resolve/master/data/train.clean.360/train.clean.360-00034-of-00062.parquet'
    f = RangeFile(url); t0 = time.time()
    pf = pq.ParquetFile(f)
    md = pf.metadata
    print('rows', md.num_rows, 'row_groups', md.num_row_groups, 'net', f.net, 'calls', f.calls, 'sec', round(time.time()-t0,1))
    print('schema', pf.schema_arrow)
    for gi in range(min(3, md.num_row_groups)):
        rg = md.row_group(gi)
        print('rg', gi, 'rows', rg.num_rows, 'bytes', rg.total_byte_size, [ (rg.column(ci).path_in_schema, rg.column(ci).total_compressed_size) for ci in range(rg.num_columns) ])
    print('net after footer', f.net, 'calls', f.calls)
    tab = pf.read_row_group(0, columns=['id','text_normalized','text_original','speaker_id'])
    print('text rg0 rows', tab.num_rows, 'net', f.net, 'calls', f.calls)
    print('first row', {k: tab.column(k)[0].as_py() for k in tab.column_names})
    fa = RangeFile(url); pfa = pq.ParquetFile(fa)
    tab2 = pfa.read_row_group(0, columns=['audio'])
    print('audio rg0', tab2.num_rows, 'net', fa.net, 'calls', fa.calls, 'first audio bytes', len(tab2.column('audio')[0].as_py()['bytes']))
if __name__ == '__main__': main()