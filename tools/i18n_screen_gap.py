# -*- coding: utf-8 -*-
"""i18n_screen_gap —— 取 MJLog 最近 N 条 `AZU_I18N::` 行的**并集**（≈当前几屏），
对账热表 + 数值模式，输出「未翻清单」（含假名）与「已覆盖清单」。

用法：
  py-run workspace:azupro/raw/azupro/tools/i18n_screen_gap.py <MJLog> [--tail 200] [--hot run/i18n_live.json]
        [--pats run/i18n_patterns.json] [--maxlen 40] [--out <tsv>]

判据：清单里的串在热表/模式里都不命中；最坏情况（热表为空）输出应等于屏上含假名串集合。
"""
import io
import json
import os
import re
import sys

KANA = re.compile(r'[\u3041-\u309f\u30a0-\u30ff\u30fc]')
TAG_RE = re.compile(r'</?[A-Za-z][^>]*>')
META_EXACT = {
    'UID', 'Enter', 'ESC', 'Shift', 'Ctrl', 'Alt', 'Tab', 'Space', 'Backspace',
    'ON', 'OFF', 'STARLIGHT', 'TIMELESSNESS', 'CHOICE', 'H', 'U', 'V', 'G', 'J', 'Y',
    'N', 'C', 'P', 'X', 'E', 'Q', 'R', 'T', 'Z', 'F', 'B', 'K', 'M', 'L', 'S', 'D', 'W', 'A', 'I', 'O',
}
KEY_RE = re.compile(r'^(F\d{1,2}|[A-Z]|\d{1,2}|/100)$')
NUM_RE = re.compile(r'^[\d\s/.,%+:\-]+$')


def is_meta(s):
    t = s.strip()
    if not t:
        return True
    if t in META_EXACT or KEY_RE.match(t) or NUM_RE.match(t):
        return True
    return len(t) <= 2 and not KANA.search(t)


def main(argv):
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    log = argv[1]
    tail = 200
    hot = None
    pats_p = None
    maxlen = 40
    out = None
    i = 2
    while i < len(argv):
        a = argv[i]
        if a == '--tail':
            tail = int(argv[i + 1]); i += 2
        elif a == '--hot':
            hot = argv[i + 1]; i += 2
        elif a == '--pats':
            pats_p = argv[i + 1]; i += 2
        elif a == '--maxlen':
            maxlen = int(argv[i + 1]); i += 2
        elif a == '--out':
            out = argv[i + 1]; i += 2
        else:
            i += 1
    here = os.path.dirname(os.path.abspath(__file__))
    hot = hot or os.path.join(here, '..', 'run', 'i18n_live.json')
    pats_p = pats_p or os.path.join(here, '..', 'run', 'i18n_patterns.json')

    table = {}
    try:
        table = json.load(io.open(hot, encoding='utf-8'))
    except Exception as e:
        print('WARN hot: %s' % (e,))
    pats = []
    try:
        pats = json.load(io.open(pats_p, encoding='utf-8'))
    except Exception as e:
        print('WARN pats: %s' % (e,))

    bodies = []
    with io.open(log, 'r', encoding='utf-8', errors='replace') as f:
        for line in f:
            if 'AZU_I18N::' not in line:
                continue
            body = line.split('AZU_I18N::', 1)[1].rstrip('\n')
            body = re.split(r'\tUID:', body, 1)[0]
            bodies.append(body)
    bodies = bodies[-tail:]

    seen = {}
    for body in bodies:
        for s in body.split('\t'):
            s = s.strip()
            if not s or is_meta(s):
                continue
            seen[s] = seen.get(s, 0) + 1

    def covered(s):
        if s in table:
            return 'HOT'
        for p in pats:
            try:
                if re.match(p.get('re', ''), s):
                    return 'PAT'
            except Exception:
                pass
        st = TAG_RE.sub('', s)
        if '（' in st:
            # 取**第一个**全角左括号：嵌套括号（「坐骑管理·长按（マウント管理（長押し））」）
            # 用 rfind 会切在「（長押し）」上，把已翻串误判成缺口（H §16 已判死 rfind 切分）。
            left = st[:st.find('（')]
            if not KANA.search(left):
                return 'DONE-CHS'
        if not KANA.search(st):
            return 'PLAIN'
        return None

    gaps = []
    counts = {}
    for s, n in seen.items():
        c = covered(s)
        counts[c] = counts.get(c, 0) + 1
        if c is None:
            gaps.append((n, s))
    gaps.sort(key=lambda r: (-r[0], len(r[1])))

    print('=' * 72)
    print('tail=%d 条 AZU_I18N 行   屏上唯一串=%d' % (len(bodies), len(seen)))
    for k in ('HOT', 'PAT', 'DONE-CHS', 'PLAIN', None):
        if k in counts:
            print('  %-9s %d' % (k if k else 'GAP', counts[k]))
    print('=' * 72)
    short = [g for g in gaps if len(g[1]) <= maxlen]
    print('GAP 共 %d 条（其中 len<=%d 的短串 %d 条）' % (len(gaps), maxlen, len(short)))
    for n, s in short:
        print('  n=%-3d %s' % (n, s))
    if out:
        with io.open(out, 'w', encoding='utf-8') as f:
            f.write('n\tlen\ttext\n')
            for n, s in gaps:
                f.write('%d\t%d\t%s\n' % (n, len(s), s))
        print('out=%s rows=%d' % (out, len(gaps)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
