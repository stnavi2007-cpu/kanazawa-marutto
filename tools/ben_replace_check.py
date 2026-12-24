#!/usr/bin/env python3
"""金沢弁辞書（BEN_DICT）の「削除」を、差し替えか本当の欠落かに分けて判定する。

使い方:
  python3 tools/ben_replace_check.py 変更前index.html 変更後index.html [記録ファイル]

判定:
  - 削除されたキーごとに、同じ変更で追加されたキーの中から「差し替え先」を探す。
    (1) 書き出し20文字が同じ、または (2) difflib の類似度が0.6以上、のどちらかに当たれば差し替え。
  - 変更前の本文（辞書の外）にキーの文がどこにも無い削除は、使われていない辞書の掃除として合格扱い。
  - 差し替え先が見つからない削除が1件でもあれば「不合格」（終了コード1）。
  - 差し替えの組は、記録ファイル（既定: tools/ben_replacements.log）に1行ずつ追記する。
"""
import difflib
import json
import re
import sys
from datetime import datetime, timedelta, timezone

PREFIX = 20
RATIO = 0.6


def load_ben(path):
    s = open(path, encoding='utf-8').read()
    m = re.search(r'var BEN_DICT = (\{.*?\});\n', s, re.S)
    if not m:
        sys.exit(f'BEN_DICT が見つかりません: {path}')
    return json.loads(m.group(1))


def body_text(path):
    s = open(path, encoding='utf-8').read()
    s = re.sub(r'var BEN_DICT = \{.*?\};\n', '', s, flags=re.S)
    s = re.sub(r'<rt>.*?</rt>|<rp>.*?</rp>', '', s, flags=re.S)
    return re.sub(r'<[^>]+>', '', s)


def best_match(key, candidates):
    best, best_r = None, 0.0
    for c in candidates:
        if key[:PREFIX] == c[:PREFIX]:
            return c, 1.0, '書き出し一致'
        r = difflib.SequenceMatcher(None, key, c).ratio()
        if r > best_r:
            best, best_r = c, r
    if best is not None and best_r >= RATIO:
        return best, best_r, f'類似度{best_r:.2f}'
    return None, best_r, ''


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    old, new = load_ben(sys.argv[1]), load_ben(sys.argv[2])
    log = sys.argv[3] if len(sys.argv) > 3 else 'tools/ben_replacements.log'
    deleted = [k for k in old if k not in new]
    added = [k for k in new if k not in old]
    changed = [k for k in old if k in new and old[k] != new[k]]
    pairs, missing, orphans = [], [], []
    old_body = body_text(sys.argv[1])
    for k in deleted:
        c, r, why = best_match(k, added)
        if c:
            pairs.append((k, c, why, r))
        elif k not in old_body:
            orphans.append(k)
        else:
            missing.append((k, c, why, r))
    now = datetime.now(timezone(timedelta(hours=9))).strftime('%Y-%m-%d %H:%M JST')
    with open(log, 'a', encoding='utf-8') as f:
        for k, c, why, _ in pairs:
            f.write(json.dumps({'時刻': now, '削除': k, '差し替え先': c, '判定': why},
                               ensure_ascii=False) + '\n')
    print(f'BEN_DICT {len(old)}件 → {len(new)}件（追加{len(added)}・削除{len(deleted)}・値変更{len(changed)}）')
    print(f'差し替え: {len(pairs)}件（記録: {log}）')
    for k, c, why, _ in pairs:
        print(f'  ✓ [{why}] {k[:40]} → {c[:40]}')
    print(f'本文で使われていない辞書の掃除: {len(orphans)}件')
    for k in orphans:
        print(f'  ・ {k[:40]}')
    print(f'差し替え先のない削除: {len(missing)}件')
    for k, _, _, r in missing:
        print(f'  ✖ （最も近い類似度{r:.2f}） {k[:60]}')
    print('判定:', '✅ 合格' if not missing else '⛔ 不合格（削除の中身を確かめてください）')
    sys.exit(1 if missing else 0)


if __name__ == '__main__':
    main()
