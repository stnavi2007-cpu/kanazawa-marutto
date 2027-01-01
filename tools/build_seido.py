#!/usr/bin/env python3
"""制度診断（知らんと損する制度カード）のデータを index.html に組み込む。

元データ：tools/seido.json（根拠の引用つき）。ここだけを直して、このプログラムを動かす。
  python3 tools/build_seido.py            # index.html の window.SEIDO と金沢弁辞書を作り直す
1件の形：id, name, by（国・石川県・金沢市など）, cat（子ども／住まい／医療／介護・高齢／障害／仕事／くらし）,
  amount, what, who, when, deadline（YYYY-MM-DD か null。過ぎると画面から自動で消える）,
  before（払う前・工事の前などに申請が必要なら true）, beforeText（印の文を変えるときだけ）,
  auto（申請いらずなら true）, place, tel, url, any（どれか1つに当てはまれば出す）, all（全部に当てはまれば出す）,
  any2（もう1組。any と any2 の両方から1つずつ当てはまれば出す）,
  grp（biz なら会社・お店・個人事業主向け）, kinds・inds（会社向けで、事業の形・仕事の種類が限られるとき）,
  status（next なら今は受付外）, season（例年の募集の時期。過去の例が見つからなければ「不明」）,
  income（所得の条件があれば true）, note, checked（公式で確かめた日）, evidence（根拠の引用）
使える印（any・all）：preg c0 c3 c6 c12 c15 c18 old single disab kaigo die buy fix eco rent akiya move quake
  lost down sick leave skill med vax sport other low
ふりがな：tools/seido_yomi.json に、文ごとのふりがな入りの形（{漢字|よみ}）を控えてある。新しい文だけ fugashi
  （pip install fugashi unidic-lite）で下書きし、画面に出すので、読みを目で確かめて、まちがいは
  tools/seido_yomi.json を直すか、よく出る語なら tools/seido_fix.txt に足して、もう一度動かす。
金沢弁：文の終わりを決まりどおりに自動で変える。自動でおかしくなる文は、その件に
  "ben": {"もとの文": "金沢弁の文"} を書くと、そちらを使う。
"""
import json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
IDX = os.path.join(HERE, '..', 'index.html')
KEEP = ['id','name','by','cat','amount','what','who','when','deadline','before','beforeText','auto','place','tel','url','any','all','income','note','checked','grp','kinds','inds','status','season','start','any2']
TAGS = set('sp div preg c0 c3 c6 c12 c15 c18 single old disab buy fix rent akiya move quake eco lost down skill leave sick low med kaigo die vax sport other b_it b_equip b_ad b_shop b_new b_start b_heir b_hire b_train b_wage b_care b_eco b_loan b_tax b_world b_event b_quake b_help'.split())
KINDS = set('k_start k_solo k_corp k_org'.split()); INDS = set('i_shop i_food i_inn i_make i_build i_serv i_care i_culture i_farm'.split())
CATS = ['子ども','住まい','医療','介護・高齢','障害','仕事','くらし']
BCATS = ['設備・IT','売る・広げる','始める・継ぐ','人を雇う・育てる','省エネ','お金を借りる・税','文化・スポーツ','相談']  # 会社・お店向け（grp が biz の件）
GEN = ['げん', 'げんて', 'げんよ']; TEN = ['てん', 'てんて', 'てんよ']
VERB = re.compile(r'[うくぐすつぬぶむる]$')
NOUN = re.compile(r'(めやす|とおり|一つ|1つ|2つ)$')

def conv(text, st):
    """1つの文のかたまりを金沢弁に。変わらなければ None"""
    out = []; hit = False
    for p in re.findall(r'[^。]+。?', text):
        dot = p.endswith('。'); q = p[:-1] if dot else p
        m = re.search(r'（[^（）]*）$', q); tail = m.group(0) if m else ''; q = q[:len(q)-len(tail)] if tail else q
        a = q
        q = q.replace('れていない', 'れとらん')
        q = re.sub(r'(っ|し|い|え|け|せ|て|ね|べ|め|れ|き|び|み|り)ている', r'\1とる', q); q = q.replace('んでいる', 'んどる')
        q = q.replace('られない', 'れん') if re.search(r'(受け|借り|預け|見)られない$', q) else q
        q = re.sub(r'(受け|借り|預け|見)られる$', r'\1れる', q)
        q = re.sub(r'(?<=[らわえせ])ない$', 'ん', q); q = re.sub(r'(?<=[めれてけ])ない$', 'ん', q)
        if re.search(r'(ない|ん)$', q) and re.search(r'ない$', a): q += GEN[st[0] % 3]; st[0] += 1
        elif re.search(r'(った|した|きた|けた|れた|えた|めた)$', q): q = q[:-1] + TEN[st[1] % 3]; st[1] += 1
        elif re.search(r'(?<=[々一-龥ァ-ヶ])だ$', q): q = q[:-1] + 'や'
        elif re.search(r'(よい|いい)$', q): q += GEN[st[0] % 3]; st[0] += 1
        elif VERB.search(q) and not NOUN.search(q): q += GEN[st[0] % 3]; st[0] += 1
        if q != a: hit = True
        out.append(q + tail + ('。' if dot else ''))
    return ''.join(out) if hit else None

def ben_map(rows):
    st = [0, 0]; m = {}
    for x in rows:
        for k in ('name','amount','what','who','when','note','place'):
            t = re.sub(r'\s+', ' ', x.get(k) or '').strip()
            if not t or t in m: continue
            v = (x.get('ben') or {}).get(t) or conv(t, st)
            if v and v != t: m[t] = v
    return m

# ── ふりがな
KJ = '一-龥々ヶ'
FIX = dict(l.split('=', 1) for l in open(os.path.join(HERE, 'seido_fix.txt'), encoding='utf-8').read().split('\n') if '=' in l and not l.startswith('#'))
FKEYS = sorted(FIX, key=len, reverse=True)
DAY = {1:'ついたち',2:'ふつか',3:'みっか',4:'よっか',5:'いつか',6:'むいか',7:'なのか',8:'ようか',9:'ここのか',10:'とおか',14:'じゅうよっか',20:'はつか',24:'にじゅうよっか'}
_T = None
hira = lambda s: ''.join(chr(ord(c)-96) if 'ァ' <= c <= 'ヶ' else c for c in s)
plain = lambda s: re.sub(r'\{([^|{}]+)\|[^{}]*\}', r'\1', s)

def okuri(surf, read):
    parts = re.findall(f'[{KJ}]+|[^{KJ}]+', surf)
    m = re.match(''.join('(.+?)' if re.match(f'[{KJ}]', p) else re.escape(hira(p)) for p in parts) + '$', read)
    if not m: return None
    g = iter(m.groups()); return ''.join('{%s|%s}' % (p, next(g)) if re.match(f'[{KJ}]', p) else p for p in parts)

def ruby(t):
    global _T
    if _T is None:
        import fugashi; _T = fugashi.Tagger()
    def flush(b):
        if ' ' in b: return ' '.join(flush(p) for p in b.split(' '))
        r = ''
        for w in _T(b):
            r += (okuri(w.surface, hira(w.feature.kana or '')) or '{%s|？？}' % w.surface) if re.search(f'[{KJ}]', w.surface) else w.surface
        return r
    res = []; pos = 0; seg = ''
    def put(x):
        nonlocal seg
        res.append(flush(seg)); seg = ''; res.append(x)
    while pos < len(t):
        rest = t[pos:]; prev = t[pos-1] if pos else ''
        m = re.match(r'(\d+)(日間|日|人)', rest)
        if m and not re.match(r'[\d.,〜]', prev or 'x') or (m and prev == '〜'):
            n = int(m.group(1)); u = m.group(2)
            if u == '人': x = {1:'{1人|ひとり}', 2:'{2人|ふたり}'}.get(n, m.group(1) + '{人|にん}')
            elif u == '日間': x = '{%s|%s}' % (m.group(0), DAY[n] + 'かん') if n in DAY and n > 1 else m.group(1) + '{日間|にちかん}'
            elif n in DAY and not (n == 1 and t[pos-1:pos] != '月'): x = '{%s|%s}' % (m.group(0), DAY[n])
            else: x = m.group(1) + '{日|にち}'
            put(x); pos += m.end(); continue
        m = re.match(r'(\d+)月', rest)
        if m and not re.match(r'[\d.,]', prev or 'x'): put(m.group(1) + '{月|がつ}'); pos += m.end(); continue
        if prev != '翌' and re.match(r'月(?=\d)', rest) and not prev.isdigit(): put('{月|つき}'); pos += 1; continue
        for k in FKEYS:
            if rest.startswith(k):
                f = FIX[k]; put(f if '{' in f else okuri(k, f) or '{%s|%s}' % (k, f)); pos += len(k); break
        else: seg += t[pos]; pos += 1
    res.append(flush(seg)); return ''.join(res)

def carry(orig_ruby, ben):
    """もとの文の読みを、金沢弁の文へそのまま移す"""
    out = ''; pos = 0
    for k, y in re.findall(r'\{([^|{}]+)\|([^{}]*)\}', orig_ruby):
        i = ben.find(k, pos); assert i >= 0, (k, ben)
        out += ben[pos:i] + '{%s|%s}' % (k, y); pos = i + len(k)
    out += ben[pos:]
    assert plain(out) == ben; return out

FIELDS = ('name','by','amount','what','who','when','note','place','beforeText','season')
def main():
    rows = json.load(open(os.path.join(HERE, 'seido.json'), encoding='utf-8'))
    ids = set()
    for x in rows:
        assert x['id'] not in ids, ('idが重複', x['id']); ids.add(x['id'])
        assert x['cat'] in (BCATS if x.get('grp') == 'biz' else CATS), (x['id'], x['cat'])
        assert set(x.get('kinds') or []) <= KINDS and set(x.get('inds') or []) <= INDS and x.get('status', 'open') in ('open', 'next'), x['id']
        for t in x.get('any', []) + x.get('all', []) + x.get('any2', []): assert t in TAGS, (x['id'], t)
        for k in ('name','by','amount','what','who','when','place','url','checked'): assert x.get(k), (x['id'], k, 'が空')
    yp = os.path.join(HERE, 'seido_yomi.json'); Y = json.load(open(yp, encoding='utf-8')) if os.path.exists(yp) else {}
    used = {re.sub(r'\s+', ' ', x[k]).strip() for x in rows for k in FIELDS if x.get(k)}
    for t in sorted(used):
        if t not in Y:
            Y[t] = ruby(t); print('📝 ふりがなの下書き（目で確かめる）：', Y[t])
    Y = {t: Y[t] for t in Y if t in used}
    for t, r in Y.items(): assert plain(r) == t and '？？' not in r, ('ふりがなが合わない', t, r)
    json.dump(Y, open(yp, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    s = open(IDX, encoding='utf-8').read()
    a = s.index('window.SEIDO=['); b = s.index('\n];\n', a)
    old = json.loads(s[a + len('window.SEIDO='):b] + '\n]')
    new = [json.dumps({k: (Y[re.sub(r'\s+', ' ', x[k]).strip()] if k in FIELDS else x[k]) for k in KEEP if x.get(k) not in (None, '', False, [])}, ensure_ascii=False).replace('</', '<\\/') for x in rows]
    s = s[:a] + 'window.SEIDO=[\n' + ',\n'.join(new) + s[b:]
    i = s.index('var BEN_DICT = ') + 15; j = s.index(';\n', i); d = json.loads(s[i:j])
    keep = set()
    for x in rows: keep |= {re.sub(r'\s+', ' ', str(x.get(k) or '')).strip() for k in ('name','amount','what','who','when','note','place')}
    for x in old:
        for k in ('what','who','when','note'):
            t = plain(re.sub(r'\s+', ' ', x.get(k) or '').strip())
            if t and t not in keep: d.pop(t, None)
    m = ben_map(rows); d.update(m)
    a = s.index('window.SEIDO_BEN=['); b = s.index('];\n', a)
    r = 'window.SEIDO_BEN=' + json.dumps([carry(Y[k], v) for k, v in m.items()], ensure_ascii=False).replace('</', '<\\/')[:-1]
    s = s[:a] + r + s[b:]
    i = s.index('var BEN_DICT = ') + 15; j = s.index(';\n', i)
    s = s[:i] + json.dumps(d, ensure_ascii=False) + s[j:]
    open(IDX, 'w', encoding='utf-8').write(s)
    print(f'制度 {len(rows)}件・金沢弁 {len(m)}文を組み込みました')

if __name__ == '__main__': main()
