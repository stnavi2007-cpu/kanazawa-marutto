#!/usr/bin/env python3
"""金沢弁の語尾のつり合い（げん／げんて／げんよ）

カードごとに、ページの上から順に金沢弁の文の終わり方を並べ、
「げん」「げんて」「げんよ」が2文続けて同じにならないように散らす（--fix）、
または続いている所を数えて報告する（検査だけ）。

  python3 tools/ben_balance.py index.html          # 検査だけ（関所から呼ぶ）
  python3 tools/ben_balance.py index.html --fix    # 散らして書き戻す
"""
import json, re, sys, collections

FAM = ('げん', 'げんて', 'げんよ')
# 文の終わり（かっこの注記が後ろに付いてもよい）
END = re.compile(r'(げんて|げんよ|げん|がや|んや|やわいね|やよ|てんて|てん|よ|や|ね)(?=(?:[（(][^（）()]*[）)])?(?:[。！？]|$))')
TARGET = {'げん': 0.45, 'げんて': 0.35, 'げんよ': 0.20}


def load(path):
    s = open(path, encoding='utf-8').read()
    i = s.index('var BEN_DICT = ')
    j = s.index(';\n', i)
    return s, i, j, json.loads(s[i + len('var BEN_DICT = '):j])


def plain(h):
    h = re.sub(r'<rt>[^<]*</rt>|<rp>[^<]*</rp>', '', h)
    h = re.sub(r'<[^>]+>', ' ', h)
    return re.sub(r'\s+', '', h)


def card_order(s, i, j, d):
    """キーをカードごとに、ページの上から順に並べる"""
    body = s[:i] + s[j:]
    parts = []
    for m in re.finditer(r'<script type="text/html" id="lazy-([^"]+)">(.*?)</script>', body, re.S):
        parts.append((m.group(1), plain(m.group(2))))
    top = plain(re.sub(r'<script.*?</script>', ' ', body, flags=re.S))
    parts.append(('top', top))
    groups = collections.defaultdict(list)
    for k in d:
        kk = re.sub(r'\s+', '', k)
        placed = False
        for cid, txt in parts:
            p = txt.find(kk)
            if p >= 0:
                groups[cid].append((p, k))
                placed = True
                break
        if not placed:
            groups['(動的)'].append((len(groups['(動的)']), k))
    out = {c: [k for _, k in sorted(v)] for c, v in groups.items() if c != '(動的)'}
    # 並び順が分からない文（プログラムが作る文・辞典など）は、1件ずつ独立に扱う
    for n, (_, k) in enumerate(groups.get('(動的)', [])):
        out[f'(動的){n}'] = [k]
    return out


def in_quote(v, pos):
    pre = v[:pos]
    return (pre.count('「') - pre.count('」') + pre.count('『') - pre.count('』')) > 0


def ends(v):
    return [m for m in END.finditer(v) if not in_quote(v, m.start())]


def check(d, order):
    probs = []
    for cid, keys in order.items():
        seq = []
        for k in keys:
            for m in ends(d[k]):
                seq.append((m.group(1), k))
        fam = [e for e, _ in seq if e in FAM]
        for (a, ka), (b, kb) in zip(seq, seq[1:]):
            if a == b and a in FAM:
                probs.append((cid, f'「{a}」が2文続いている', kb))
        if len(fam) >= 6:
            share = fam.count('げん') / len(fam)
            if share > 0.6:
                probs.append((cid, f'「げん」ばかり（げん系{len(fam)}文のうち{share:.0%}）', ''))
    return probs


def fix(d, order):
    changed = 0
    for cid, keys in order.items():
        prev = None
        cnt = collections.Counter()
        for k in keys:
            v = d[k]
            out, last = [], 0
            for m in ends(v):
                e = m.group(1)
                if e in FAM:
                    n = sum(cnt[x] for x in FAM) + 1
                    cands = [x for x in FAM if x != prev]
                    # 目標の割合からいちばん足りないものを選ぶ
                    best = min(cands, key=lambda x: (cnt[x] / n) - TARGET[x])
                    if best != e:
                        out.append(v[last:m.start()] + best)
                        last = m.end()
                    e = best
                    cnt[e] += 1
                prev = e
            if out:
                nv = ''.join(out) + v[last:]
                if nv != v:
                    d[k] = nv
                    changed += 1
    return changed


def main():
    path = sys.argv[1]
    s, i, j, d = load(path)
    order = card_order(s, i, j, d)
    if '--fix' in sys.argv:
        n = fix(d, order)
        s = s[:i + len('var BEN_DICT = ')] + json.dumps(d, ensure_ascii=False) + s[j:]
        open(path, 'w', encoding='utf-8').write(s)
        print(f'つり合いを直した文：{n}件')
        d = json.loads(s[i + len('var BEN_DICT = '):s.index(';\n', i)])
    probs = check(d, order)
    print(f'[語尾のつり合い] 問題 {len(probs)}件')
    for cid, why, k in probs[:40]:
        print(f'  ✖ {cid}｜{why}｜{k[:40]}')
    sys.exit(1 if probs else 0)


if __name__ == '__main__':
    main()
