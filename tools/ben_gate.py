#!/usr/bin/env python3
"""金沢弁の関所（ben_gate）

金沢弁ボタンの「変換漏れ」と「辞書の書きまちがい」を、公開の前に止める関所。
1つでも引っかかったら「⛔ 公開停止」で終了コード1を返す。通るまで公開しない。

使い方:
  python3 tools/ben_gate.py index.html            # 辞書の検査＋WebKitで全カードを実際に開く検査
  python3 tools/ben_gate.py index.html --static   # 辞書の検査だけ（WebKitが無い環境用。これだけでは公開不可）

検査の中身:
 [1] 辞書の値に、ありえない語尾がないか
     ・過去形＋げん（〜たげん・〜だげん）
     ・五段動詞の過去のまちがい（ありてん・まとまりてん・相次ぎてん など）
     ・ら抜きでない可能形＋げん（見られるげん・食べられるげん など。受け身の「演じられる」等は対象外）
 [2] 辞書の値で、見出し（本文）の漢字を消したり、ひらがなに変えたりしていないか
     （本文の漢字にはふりがなが付くため、漢字を書き換えるとその文がまるごと切りかわらない。
      例：何も→なんも、違い→ちがい、来ない→こん）
 [4] 辞書の値（金沢弁の文）に、標準語の語尾（です・ます・ています等）が1つでも残っていないか
     （最初の1文だけ直して、あとの文が標準語のまま、を止める。「」の引用の中は対象外）
 [5] 語尾のつり合い：カードごとに上から順に見て、「げん／げんて／げんよ」「てん／てんて／てんよ」「や／やよ／やわいね」のどれも、同じ終わり方が2文続いていないか、
     「げん」ばかりに偏っていないか（直すときは python3 tools/ben_balance.py index.html --fix）
 [3] サイトを WebKit で開き、全カード・全タブ・全たたみを開いて金沢弁オンにし、
     標準語の語尾のまま残っている文がないか。
     わざと変えない文（市の文書の引用・名詞だけの見出しなど）は tools/ben_allow.json に
     文をそのまま登録したものだけ通す。文が1文字でも変われば、また止まる。
"""
import json, re, sys, os, time, subprocess, tempfile, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

HERE = os.path.dirname(os.path.abspath(__file__))
ALLOW = os.path.join(HERE, 'ben_allow.json')

BAD_FORMS = [
    (r'[たっ]げん', '過去形＋げん（なってん／なったんや にする）'),
    (r'(?<![ぁ-ん])だげん', '過去形＋げん'),
    (r'(上回り|下回り|回り|振り返り|張り|祈り|譲り|握り|眠り|あり|分かり|わかり|減り|まとまり|作り|贈り|送り|見つかり|なり|入り|取り|乗り|残り|終わり|始まり|決まり|変わり|集まり|広がり|上がり|下がり|かかり|掛かり|頑張り|守り|祭り|切り|配り|座り|移り|語り|戻り|走り|知り|帰り|通り|渡り|参り|至り|当たり|加わり|関わり|伝わり|携わり|向かい|払い|言い|思い|使い|会い|買い|習い|願い|行い|歌い|戦い|笑い|手伝い|洗い|拾い|会い|持ち|立ち|勝ち|待ち|打ち|保ち|育ち|相次ぎ|泳ぎ|急ぎ|稼ぎ|継ぎ|読み|住み|進み|込み|休み|済み|頼み|盛り込み|生み|悩み|望み|飲み|編み|喜び|選び|呼び|学び|遊び|並び|結び|運び|死に)てん', '五段動詞の過去のまちがい（例：ありてん→あってん、相次ぎてん→相次いでん）'),
    (r'(?<![おこそとのほもよろごぞどぼぽう])としとる', '「〜としとる」は使わない（恐れがあるとしとるげん→恐れがあるげん／恐れがあるげんよ。人の発表なら「〜と言うとる」）'),
    (r'(ある|おる|する|なる|いる|やる|来る|とる|てる|れる|せる|ない|ん)ねん(?![ぁ-ん])', '関西弁の「ねん」（金沢弁は「げん」：あるげん）'),
    (r'(?<![ぁ-ん])(見|来|食べ|着|寝|受け|借り|起き|降り)られるげん', '可能形はら抜き（見られるげん→見れるげん）'),
]
KANJI = re.compile(r'[\u4e00-\u9fff々]')
STD_END = re.compile(r'(です|ます|でした|ました|ません|ましょう|ています|ている|ていた|ていない|でしょう)(?=[。！？!?）)、（(\s▶・]|$)')


def strip_quotes(t):
    # 「」『』の中（市の文書や発言の引用）は対象外にする
    prev = None
    while prev != t:
        prev = t
        t = re.sub(r'「[^「」]*」|『[^『』]*』', '「」', t)
    return t


def load(path):
    s = open(path, encoding='utf-8').read()
    i = s.index('var BEN_DICT = ')
    j = s.index(';\n', i)
    return s, json.loads(s[i + len('var BEN_DICT = '):j])


def is_subseq(a, b):
    it = iter(b)
    return all(c in it for c in a)


def static_check(d, allow=frozenset()):
    errs = []
    for k, v in d.items():
        for pat, why in BAD_FORMS:
            for m in re.finditer(pat, v):
                # 本文（見出し）にもともと同じ形があるものは対象外（引用・固有名詞）
                if m.group(0) in k:
                    continue
                errs.append(('語尾', why, v[max(0, m.start() - 20):m.end() + 5], k))
        # [4] 金沢弁の値に、標準語の語尾が残っていないか（半分だけ直した文を止める）
        for m in ([] if k in allow else STD_END.finditer(strip_quotes(v))):
            vq = strip_quotes(v)
            errs.append(('語尾残り', '金沢弁の文に標準語の語尾が残っている（文の途中も含め全部直す）', vq[max(0, m.start() - 25):m.end() + 4], k))
        kk = KANJI.findall(k)
        vk = KANJI.findall(v)
        if not is_subseq(kk, vk):
            # どの漢字が消えたか
            cnt = collections.Counter(kk) - collections.Counter(vk)
            lost = ''.join(cnt.elements()) or '（順番の入れかわり）'
            errs.append(('漢字', '本文の漢字を消した・ひらがなにした（その文がまるごと切りかわらない）', lost, k))
    return errs


DYN_JS = r"""
var ALWAYS={H1:1,H2:1,H3:1,H4:1,H5:1,H6:1,P:1,LI:1,TD:1,TH:1,DD:1,DT:1,SUMMARY:1,CAPTION:1};
var DIRECT={DIV:1,SPAN:1,A:1,BUTTON:1,LABEL:1,OPTION:1,SECTION:1,ARTICLE:1,BLOCKQUOTE:1,FIGCAPTION:1,TD:1,TH:1,B:1,STRONG:1,EM:1,SMALL:1};
function hasDT(el){for(var i=0;i<el.childNodes.length;i++){var n=el.childNodes[i];if(n.nodeType===3&&/\S/.test(n.nodeValue))return true;}return false;}
function cand(el){var t=el.nodeName;if(ALWAYS[t])return true;if(DIRECT[t])return hasDT(el);return false;}
function txt(el){var c=el.cloneNode(true);c.querySelectorAll('rt,rp').forEach(x=>x.remove());return c.textContent.replace(/\s+/g,' ').trim();}
function inBen(el){var p=el;while(p){if(p._ben)return true;p=p.parentElement;}return false;}
var re=/(です|ます|でした|ました|ません|ましょう|ている|ていた|ています|ていない|てる|てた|でしょう|しよう|みよう|ようね|んだ|だよ|だね|だった|だから|じゃない|ではない|ない|だ)(?=[。！？!?」）)、\s▶（(・]|$)/;
var out=[],seen=new Set();
document.querySelectorAll('body *').forEach(function(el){
  if(!cand(el))return;
  if(el.closest('script,style,svg,noscript,template'))return;
  if(inBen(el))return;
  var t=txt(el); if(t.length<4||seen.has(t))return;
  if(!re.test(t))return;
  var p=el.parentElement,skip=false;while(p){if(cand(p)&&!inBen(p)&&txt(p)===t){skip=true;break;}p=p.parentElement;}
  if(skip)return;
  seen.add(t);
  var sec=el.closest('section.cat-panel[id]');
  out.push([sec?sec.id:'top',t,el.getAttribute('data-ben-orig')||'']);
});
return out;
"""


def dynamic_check(path):
    from selenium import webdriver
    from selenium.webdriver.webkitgtk.service import Service
    tmp = tempfile.mkdtemp()
    page = os.path.join(tmp, 'site.html')
    subprocess.run(['cp', os.path.abspath(path), page], check=True)
    host = os.path.join(tmp, 'host.html')
    open(host, 'w').write('<!doctype html><html><body style="margin:0"><iframe id="f" src="site.html" '
                          'style="width:390px;height:844px;border:0"></iframe></body></html>')
    os.environ.setdefault('WEBKIT_DISABLE_DMABUF_RENDERER', '1')  # 絵をかく部品がCPUと合わず落ちるのを防ぐ（点検の中身は同じ）
    d = webdriver.WebKitGTK(service=Service('/usr/bin/WebKitWebDriver'))
    try:
        d.set_window_size(500, 950)
        d.get('file://' + host)
        time.sleep(10)
        d.switch_to.frame(d.find_element('id', 'f'))
        ids = d.execute_script("return [...document.querySelectorAll('section.cat-panel[id]')].map(s=>s.id)")
        for i in ids:
            try:
                d.execute_script("openCat(arguments[0])", i)
                time.sleep(0.3)
            except Exception:
                pass
        # すべての種類のタブを押して、中身を作らせる（rn-tab・money-tab・ptab ほか）
        d.execute_script("""document.querySelectorAll('.rn-tab,.money-tab,[onclick*="ptab("],[onclick*="Tab("],[role=tab]').forEach(t=>{try{t.click()}catch(e){}})""")
        time.sleep(3)
        d.execute_script("document.querySelectorAll('details').forEach(x=>x.open=true)")
        time.sleep(2)
        # 切りかえる前の文（＝辞書の見出しにすべき文）を覚えておく
        d.execute_script("""function tx(el){var c=el.cloneNode(true);c.querySelectorAll('rt,rp').forEach(x=>x.remove());return c.textContent.replace(/\\s+/g,' ').trim();}
document.querySelectorAll('body *').forEach(function(el){if(el.closest('script,style,svg,noscript,template'))return;try{el.setAttribute('data-ben-orig',tx(el))}catch(e){}});""")
        d.execute_script("toggleBen()")
        time.sleep(25)
        res = d.execute_script(DYN_JS)
        global SEC_TEXT
        SEC_TEXT = d.execute_script("""var out=[];document.querySelectorAll('section.cat-panel[id], [id^=kyou]').forEach(function(s){var c=s.cloneNode(true);c.querySelectorAll('rt,rp,script,style').forEach(x=>x.remove());c.querySelectorAll('p,li,div,h1,h2,h3,h4,summary,dt,dd,br,td,th').forEach(x=>x.insertAdjacentText('beforeend','\\n'));out.push([s.id,c.textContent]);});return out;""")
    finally:
        d.quit()
    return ids, res


SEC_TEXT = None


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    path = sys.argv[1]
    static_only = '--static' in sys.argv
    _, d = load(path)
    allow = set(json.load(open(ALLOW, encoding='utf-8'))) if os.path.exists(ALLOW) else set()
    ng = False
    print(f'金沢弁の関所：辞書 {len(d)}件')
    se = static_check(d, allow)
    print(f'[1][2] 辞書の書きまちがい：{len(se)}件')
    for kind, why, frag, k in se[:60]:
        print(f'  ✖ {kind}｜{why}｜「{frag}」｜見出し：{k[:50]}')
    if se:
        ng = True
    # [5] 語尾のつり合い（げん・げんて・げんよ を散らす。同じ終わり方を2文続けない）
    import ben_balance as BB
    BB.PATH = path
    s_, i_, j_, d_ = BB.load(path)
    bp = BB.check(d_, BB.card_order(s_, i_, j_, d_))
    print(f'[5] 語尾のつり合い：{len(bp)}件')
    for cid, why, k in bp[:40]:
        print(f'  ✖ {cid}｜{why}｜{k[:40]}')
    if bp:
        ng = True
    if static_only:
        print('[3] 実際に開く検査：未実施（--static）。WebKitで[3]を通すまで公開しないこと。')
        print('判定: ⛔ 公開停止' if ng else '判定: ⚠️ 辞書の検査は合格（[3]が未実施のため公開はまだ不可）')
        sys.exit(1)
    ids, res = dynamic_check(path)
    left = [(r[0], r[1], r[2] if len(r) > 2 else '') for r in res if r[1] not in allow]
    print(f'[3] 開いたカード {len(ids)}枚／標準語のまま残った文 {len(res)}件（うち登録済みの例外 {len(res) - len(left)}件）')
    for sec, t, _o in left[:80]:
        print(f'  ✖ {sec}｜{t[:110]}')
    if len(left) > 80:
        print(f'  …ほか {len(left) - 80}件')
    if left:
        ng = True
        json.dump(left, open(os.path.join(tempfile.gettempdir(), 'ben_gate_left.json'), 'w'), ensure_ascii=False, indent=0)
        print(f'  （全件：{os.path.join(tempfile.gettempdir(), "ben_gate_left.json")}）')
    # [6] 画面に出た金沢弁の文を、上から順に読んで同じ終わり方が2文続いていないか（段落をまたいでも）
    rp = []
    for sid, txt in (SEC_TEXT or []):
        seq = []
        for m in BB.END.finditer(txt):
            if BB.in_quote(txt, m.start()):
                continue
            st = max(txt.rfind('。', 0, m.start()), txt.rfind('\n', 0, m.start()))
            seq.append((m.group(1), txt[st + 1:m.end()].strip()))
        for (a, sa), (b, sb) in zip(seq, seq[1:]):
            if a == b and a in BB.FAM_OF and sa != sb:
                rp.append((sid, a, sa[-40:], sb[-40:]))
    json.dump(rp, open(os.path.join(tempfile.gettempdir(), 'ben_gate_repeat.json'), 'w'), ensure_ascii=False)
    print(f'[6] 画面で同じ終わり方が2文続いた所：{len(rp)}件')
    for sid, a, sa, sb in rp[:40]:
        print(f'  ✖ {sid}｜「{a}」｜…{sa} → …{sb}')
    if rp:
        ng = True
    print('判定: ⛔ 公開停止' if ng else '判定: ✅ 金沢弁の関所を通過')
    sys.exit(1 if ng else 0)


if __name__ == '__main__':
    main()
