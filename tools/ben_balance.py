#!/usr/bin/env python3
"""金沢弁の語尾のつり合い（げん／げんて／げんよ）

カードごとに、ページの上から順に金沢弁の文の終わり方を並べ、
「げん」「げんて」「げんよ」が2文続けて同じにならないように散らす（--fix）、
または続いている所を数えて報告する（検査だけ）。

  python3 tools/ben_balance.py index.html          # 検査だけ（関所から呼ぶ）
  python3 tools/ben_balance.py index.html --fix    # 散らして書き戻す
"""
import json, re, sys, collections

# 同じ仲間の中で入れかえる（同じ終わり方を2文続けない）
FAMS = [('げん', 'げんて', 'げんよ'), ('てん', 'てんて', 'てんよ'), ('や', 'やよ', 'やわいね')]
FAM = FAMS[0]
FAM_OF = {e: f for f in FAMS for e in f}
# 文の終わり（かっこの注記が後ろに付いてもよい）
END = re.compile(r'(げんて|げんよ|げん|てんて|てんよ|てん|がや|んや|やわいね|やよ|よ|や|ね)(?=(?:[（(][^（）()]*[）)])?(?:[。！？]|$))')
TARGET = {'げん': 0.45, 'げんて': 0.35, 'げんよ': 0.20,
          'てん': 0.45, 'てんて': 0.35, 'てんよ': 0.20,
          'や': 0.55, 'やよ': 0.25, 'やわいね': 0.20}


def load(path):
    s = open(path, encoding='utf-8').read()
    i = s.index('var BEN_DICT = ')
    j = s.index(';\n', i)
    return s, i, j, json.loads(s[i + len('var BEN_DICT = '):j])


def plain(h):
    h = re.sub(r'<rt>[^<]*</rt>|<rp>[^<]*</rp>', '', h)
    h = re.sub(r'<[^>]+>', ' ', h)
    return re.sub(r'\s+', '', h)


def card_texts(s, i, j):
    body = s[:i] + s[j:]
    parts = []
    for m in re.finditer(r'<script type="text/html" id="lazy-([^"]+)">(.*?)</script>', body, re.S):
        parts.append((m.group(1), plain(m.group(2))))
    import os
    kj = os.path.join(os.path.dirname(os.path.abspath(PATH)), 'kyou.json')
    if os.path.exists(kj):
        try:
            k = json.load(open(kj, encoding='utf-8'))
            for n, it in enumerate(k.get('items', [])):
                parts.append((f'kyou{n}', plain(' '.join(str(it.get(x, '')) for x in ('t', 'b')))))
        except Exception:
            pass
    parts.append(('top', plain(re.sub(r'<script.*?</script>', ' ', body, flags=re.S))))
    return parts


def composites(d):
    """「見出し＋本文」の重ねキー（📌数字から見えること＋本文 など）→ (見出し, 本文キー)"""
    norm = {re.sub(r'\s+', '', k): k for k in d}
    out = {}
    for k in d:
        kk = re.sub(r'\s+', '', k)
        for n in range(2, 20):
            rest = kk[n:]
            if rest in norm and len(rest) > 8 and norm[rest] != k:
                out[k] = (k[:len(k) - len(norm[rest])] if k.endswith(norm[rest]) else None, norm[rest])
                break
    return out


def card_order(s, i, j, d):
    """カードごとに、ページの上から順に（同じ文が何度出てきても全部）キーを並べる"""
    comp = composites(d)
    keys = sorted((k for k in d if k not in comp and len(re.sub(r'\s+', '', k)) >= 4),
                  key=lambda k: -len(k))
    out = {}
    for cid, txt in card_texts(s, i, j):
        hits = []
        taken = bytearray(len(txt))
        for k in keys:
            kk = re.sub(r'\s+', '', k)
            st = txt.find(kk)
            while st >= 0:
                if not any(taken[st:st + len(kk)]):
                    hits.append((st, k))
                    taken[st:st + len(kk)] = b'\x01' * len(kk)
                st = txt.find(kk, st + 1)
        if hits:
            out[cid] = [k for _, k in sorted(hits)]
    placed = {k for v in out.values() for k in v}
    for n, k in enumerate(k for k in d if k not in placed):
        out[f'(単独){n}'] = [k]
    return out


def in_quote(v, pos):
    pre = v[:pos]
    return (pre.count('「') - pre.count('」') + pre.count('『') - pre.count('』')) > 0


def ends(v):
    return [m for m in END.finditer(v) if not in_quote(v, m.start())]


def seq_of(d, keys):
    seq = []
    for n, k in enumerate(keys):
        for e_i, m in enumerate(ends(d[k])):
            seq.append((m.group(1), k, e_i, n))
    return seq


def check(d, order):
    probs = []
    for cid, keys in order.items():
        seq = seq_of(d, keys)
        for (a, ka, _, na), (b, kb, _, nb) in zip(seq, seq[1:]):
            if a == b and a in FAM_OF and ka == kb and na == nb:  # 1つの文の中（段落をまたぐ分は関所[6]が画面で見る）
                probs.append((cid, f'「{a}」が2文続いている', kb))
        for F in FAMS:
            fam = [x[0] for x in seq if x[0] in F]
            if len(fam) >= 6:
                share = fam.count(F[0]) / len(fam)
                if share > 0.6:
                    probs.append((cid, f'「{F[0]}」ばかり（{F[0]}系{len(fam)}文のうち{share:.0%}）', ''))
    return probs


def set_end(v, idx, new):
    ms = ends(v)
    m = ms[idx]
    return v[:m.start()] + new + v[m.end():]


def fix(d, order):
    uses = collections.Counter(k for keys in order.values() for k in keys)
    changed = set()
    cnt = collections.Counter()
    for _ in range(6):
        moved = False
        for cid, keys in order.items():
            seq = seq_of(d, keys)
            for x in range(1, len(seq)):
                a, ka, ia, na = seq[x - 1]
                b, kb, ib, nb = seq[x]
                if a != b or a not in FAM_OF or not (ka == kb and na == nb):
                    continue
                F = FAM_OF[a]
                nxt = seq[x + 1][0] if x + 1 < len(seq) else None
                prv = seq[x - 2][0] if x >= 2 else None
                # 何か所でも使われる文（共通の決まり文句）は動かさず、相手のほうを直す
                if uses[kb] > 1 and uses[ka] == 1:
                    tk, ti, avoid = ka, ia, {b, prv}
                else:
                    tk, ti, avoid = kb, ib, {a, nxt}
                cands = [e for e in F if e not in avoid] or [e for e in F if e != a]
                n = sum(cnt[e] for e in F) + 1
                best = min(cands, key=lambda e: (cnt[e] / n) - TARGET[e])
                d[tk] = set_end(d[tk], ti, best)
                cnt[best] += 1
                changed.add(tk)
                moved = True
                seq = seq_of(d, keys)
        if not moved:
            break
    # 「げん」「てん」「や」ばかりにならないよう、割合もならす
    for cid, keys in order.items():
        for F in FAMS:
            for _ in range(200):
                seq = seq_of(d, keys)
                fam = [x[0] for x in seq if x[0] in F]
                if len(fam) < 6 or fam.count(F[0]) / len(fam) <= 0.55:
                    break
                c2 = collections.Counter(fam)
                done = False
                for x, (e, k, ix, _n) in enumerate(seq):
                    if e != F[0] or uses[k] > 1:
                        continue
                    nb = {seq[x - 1][0] if x else None, seq[x + 1][0] if x + 1 < len(seq) else None}
                    cands = [y for y in F[1:] if y not in nb]
                    if not cands:
                        continue
                    best = min(cands, key=lambda y: c2[y] / len(fam) - TARGET[y])
                    d[k] = set_end(d[k], ix, best)
                    changed.add(k)
                    done = True
                    break
                if not done:
                    break
    # 重ねキーは本文キーと同じ終わり方にそろえる
    for k, (head, base) in composites(d).items():
        if head is not None and d[k] != head + d[base]:
            hv = d[k][:len(d[k]) - len(d[base])] if False else head
            d[k] = hv + d[base]
            changed.add(k)
    return len(changed)


PATH = 'index.html'


def main():
    global PATH
    path = sys.argv[1]
    PATH = path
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
