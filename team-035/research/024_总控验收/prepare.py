from pathlib import Path
q=Path(__file__).resolve().parent
z=q.parent/'024/ZCode-A'
out=q/'runner';(out/'logs').mkdir(exist_ok=True,parents=True)
s=(z/'train24.py').read_text(encoding='utf8')
start=s.index('            gv =');end=s.index('            opt.zero_grad',start)
s=s[:start]+'            gn, pair_cos = {}, {} # skip 4 diagnostic-only backward passes; retain total and channel gradients\n'+s[end:]
s=s.replace('024 ZCode-A ·','025 Codex ·')
(out/'train_fast.py').write_text(s,encoding='utf8')
(out/'CONFIG_024.json').write_bytes((z/'CONFIG_024.json').read_bytes())
