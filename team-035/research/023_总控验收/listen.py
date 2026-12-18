from audit23 import *
root=r/'Harness-A'
known={x['sha256'] for x in read(d/'020_总控验收/human12.csv')}
items=[]
for x in read(root/'BLIND_MANIFEST.csv'):
 h=x['wav_sha256'];k=x['blind_id']
 assert sha(root/'blind'/(k+'.wav'))==h
 if h not in known:items.append(dict(id=k,sha=h,text=x['text']))
assert len(items)==len({x['sha'] for x in items})==20
page="""<!doctype html><html lang=zh-CN><meta charset=utf-8><title>英文录音听辨 · 023</title>
<style>body{font:17px/1.65 system-ui;background:#f1f5f6;color:#183640;margin:5vh auto;max-width:720px;padding:16px}main{background:white;padding:30px;border-radius:20px}button{font:inherit;padding:9px 14px;margin:5px;border-radius:9px;background:white;border:1px solid #adc3c6;color:inherit;cursor:pointer}button.on,#save{background:#11665d;color:white}audio,progress{width:100%;accent-color:#11665d}small{color:#446069}h2{min-height:74px}button:disabled{opacity:.45}</style>
<main><b>023　/　英文录音听辨</b><p>只判断听到的内容是否与英文一致。口音、语速和音色不影响判断。不确定可以跳过。无需录音，页面不联网。</p><progress max=20 id=bar></progress><small id=info></small><h2 id=sentence></h2><audio controls id=player></audio><p id=buttons></p><button id=back>上一条</button><button id=next>下一条</button><button id=save>导出判断</button><p><small id=msg>可随时导出部分结果。关闭前请先导出，浏览器未必允许本地保存。</small></p></main>
<script>
const rows=DATA, choices=['内容一致且完整','有截断','漏读或错读','噪声或串音影响判断','不确定'],key='aitoy023_'+rows[0].sha;
let answers={},i=0;try{answers=JSON.parse(localStorage.getItem(key)||'{}')}catch{}
const el=id=>document.getElementById(id);
function draw(){let x=rows[i];el('sentence').textContent=x.text;el('player').src='../023/Harness-A/blind/'+x.id+'.wav';el('buttons').replaceChildren();
for(let label of choices){let b=document.createElement('button');b.textContent=label;b.className=answers[x.sha]===label?'on':'';b.onclick=()=>{answers[x.sha]=label;try{localStorage.setItem(key,JSON.stringify(answers))}catch{}if(i<19)i++;draw()};el('buttons').append(b)}
let n=rows.filter(t=>answers[t.sha]).length;el('info').textContent='第 '+(i+1)+' / 20 条　'+x.id+'　已判断 '+n+' 条';el('bar').value=n;el('back').disabled=!i;el('next').disabled=i===19}
el('back').onclick=()=>{i--;draw()};el('next').onclick=()=>{i++;draw()};
el('save').onclick=()=>{let a=document.createElement('a');a.download='review023.json';a.href=URL.createObjectURL(new Blob([JSON.stringify(rows.filter(t=>answers[t.sha]).map(t=>({blind_id:t.id,sha:t.sha,judgment:answers[t.sha]})),null,2)],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)};draw()</script></html>"""
(q/'试听20条.html').write_text(page.replace('DATA',json.dumps(items)),encoding='utf8')
