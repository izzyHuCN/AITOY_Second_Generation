from pathlib import Path as P
import csv,json,hashlib
q=P(__file__).resolve().parent
a=q.parent/'018/Harness-A'
rs=list(csv.DictReader((a/'LOCAL_LISTEN_SHORTLIST.csv').open(encoding='utf-8-sig')))
for r in rs:
 p=a/r['audio_relpath']
 assert p.resolve().is_relative_to(a.resolve()) and hashlib.sha256(p.read_bytes()).hexdigest()==r['audio_sha256']
assert len(rs)==12
data=[dict(id=r['id'],text=r['text'],file='../018/Harness-A/'+r['audio_relpath'].replace(chr(92),'/'),sha=r['audio_sha256']) for r in rs]
s="""<!doctype html><html lang="zh-CN"><meta charset=utf-8><title>12 条本地听辨</title>
<style>body{background:#f1f6f7;color:#133749;max-width:830px;margin:36px auto;font:16px/1.6 system-ui;padding:0 15px}article,header{padding:18px;background:white;border-radius:12px;margin:12px 0}audio{width:100%}b{font-size:20px}button,select{font:inherit;padding:6px;border-radius:6px;border:1px solid #aac}header{position:sticky;top:0;z-index:2}button{background:#16495d;color:white}span{margin:15px}</style>
<h1>待复核录音 · 12 条</h1><p>先听语音，再展开参考句。请按听到的内容判断，口音不影响内容判断。操作只在本机完成。导出结果后再关闭页面。</p>
<header><button id="save">导出本地判断</button><span id="progress"></span></header><main></main>
<script>const rows=DATA, root=document.querySelector('main'), options=['未听','内容一致且完整','有截断','漏读或错读','噪声干扰','无法确定'];
function refresh(){document.querySelector('#progress').textContent=rows.filter(x=>x.judgment!==options[0]).length+' / 12 已判断'}
for(const r of rows){const e=document.createElement('article');e.innerHTML='<b></b><audio controls preload="none"></audio><details><summary>参考句</summary><p></p></details><select></select>';e.querySelector('b').textContent=r.id;e.querySelector('audio').src=r.file;e.querySelector('p').textContent=r.text;const s=e.querySelector('select');options.forEach(t=>s.add(new Option(t,t)));r.judgment=options[0];s.onchange=()=>{r.judgment=s.value;refresh()};root.append(e)}
refresh();document.querySelector('#save').onclick=()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(rows.map(({id,sha,judgment})=>({id,sha,judgment})),null,2)],{type:'application/json'}));a.download='review12.json';a.click()};</script></html>"""
(q/'试听12条.html').write_text(s.replace('DATA',json.dumps(data,ensure_ascii=False).replace('<','\\u003c')),encoding='utf8')
