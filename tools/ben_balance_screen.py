#!/usr/bin/env python3
"""関所[6]（画面で同じ終わり方が2文続いた所）の一覧から、辞書の値の語尾を入れかえて直す。
  xvfb-run -a python3 tools/ben_gate.py index.html   # → /tmp/ben_gate_repeat.json
  python3 tools/ben_balance_screen.py index.html     # 直す（関所をもう一度通す）
"""
import json, os, sys, tempfile, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ben_balance as BB

path = sys.argv[1]
rp = json.load(open(os.path.join(tempfile.gettempdir(), 'ben_gate_repeat.json'), encoding='utf-8'))
s, i, j, d = BB.load(path)
cnt = collections.Counter()
fixed = miss = 0
for sid, a, sa, sb in rp:
    F = BB.FAM_OF[a]
    frag = sb[-25:]
    hits = [k for k, v in d.items() if frag in v]
    if not hits:
        miss += 1
        continue
    for k in hits:
        v = d[k]
        p = v.find(frag) + len(frag)
        ms = BB.ends(v)
        idx = [n for n, m in enumerate(ms) if m.end() == p]
        if not idx:
            continue
        n = idx[0]
        nxt = ms[n + 1].group(1) if n + 1 < len(ms) else None
        cands = [e for e in F if e != a and e != nxt] or [e for e in F if e != a]
        best = min(cands, key=lambda e: cnt[e] - BB.TARGET[e] * 10)
        d[k] = BB.set_end(v, n, best)
        cnt[best] += 1
        fixed += 1
s = s[:i + len('var BEN_DICT = ')] + json.dumps(d, ensure_ascii=False) + s[j:]
open(path, 'w', encoding='utf-8').write(s)
print(f'画面の続きを直した文：{fixed}件／見つからん：{miss}件')
