#!/usr/bin/env python3
"""jiji.json の正解 a を、選択肢の番号（0〜選択肢の数-1 の整数）にそろえる。
文字で入っていたら選択肢の中から番号を探して直す。直せないものがあれば終了コード1。"""
import json, sys
p = sys.argv[1] if len(sys.argv) > 1 else 'jiji.json'
J = json.load(open(p, encoding='utf-8'))
fixed, bad = [], []
for d, v in J.items():
    a, o = v.get('a'), v.get('o', [])
    if isinstance(a, int) and not isinstance(a, bool) and 0 <= a < len(o):
        continue
    if isinstance(a, str) and a in o:
        v['a'] = o.index(a); fixed.append(d)
    elif isinstance(a, str) and a.isdigit() and int(a) < len(o):
        v['a'] = int(a); fixed.append(d)
    else:
        bad.append(d)
if fixed:
    json.dump(J, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f'jiji：番号に直した {len(fixed)}件 {fixed}／直せない {len(bad)}件 {bad}')
sys.exit(1 if bad else 0)
