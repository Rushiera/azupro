# -*- coding: utf-8 -*-
"""i18n 缺口扫描 —— 从 MJLog 的 `AZU_I18N::` 行提取屏上文本，按热表/seen 对账出缺口清单。

用法：
  py-run workspace:azupro/raw/azupro/tools/i18n_gap_scan.py <log1> [log2 ...] \
      [--hot run/i18n_live.json] [--seen run/i18n_seen.jsonl] [--out <tsv>] [--top N]

分类：
  translated  含「（」且括号外无假名            → 已翻（形态 中文（日文））
  half        含「（」但括号外仍有假名          → 半翻（拼接串，后缀/前缀未翻）
  jp          整串含假名                        → 未翻
  plain       无假名、非 meta                   → 中文/英文/数字，不是缺口
  meta        按键名 / 纯数字 / UID / 时长     → 忽略

判据：tsv 的 jp+half 行数 == stdout 汇总的 gap 数；每条带 n（出现次数）与首末时间。
"""
import io
import json
import os
import re
import sys
import collections

KANA = re.compile(r'[\u3040-\u30ff\uff66-\uff9f]')
META_EXACT = {
    'UID', 'Enter', 'ESC', 'Shift', 'Ctrl', 'Alt', 'Tab', 'Space', 'Backspace',
    'ON', 'OFF', 'STARLIGHT', 'TIMELESSNESS', 'CHOICE', 'H', 'U', 'V', 'G', 'J', 'Y',
    'N', 'C', 'P', 'X', 'E', 'Q', 'R', 'T', 'Z', 'F', 'B', 'K', 'M', 'L', 'S', 'D', 'W', 'A', 'I', 'O',
}
TIME_RE = re.compile(r'^\[(\d\d):(\d\d):(\d\d\.\d+)\]')
NUM_RE = re.compile(r'^[\d\s/.,%+:\-]+$')
KEY_RE = re.compile(r'^(F\d{1,2}|[A-Z]|\d{1,2})$')
TAG_RE = re.compile(r'</?[A-Za-z][^>]*>')


def classify(s):
    t = s.strip()
    if not t:
        return 'meta'
    if t in META_EXACT or KEY_RE.match(t) or NUM_RE.match(t):
        return 'meta'
    if len(t) <= 2 and not KANA.search(t):
        return 'meta'
    stripped = TAG_RE.sub('', t)
    if '（' in stripped:
        i = stripped.rfind('（')
        left = stripped[:i]
        if not KANA.search(left):
            return 'translated'
        return 'half'
    if KANA.search(stripped):
        return 'jp'
    return 'plain'


def parse_log(path, counter, first, last):
    n_lines = 0
    with io.open(path, 'r', encoding='utf-8', errors='replace') as f:
        for line in f:
            if 'AZU_I18N::' not in line:
                continue
            n_lines += 1
            m = TIME_RE.match(line)
            ts = (m.group(1) + ':' + m.group(2) + ':' + m.group(3)) if m else '-'
            body = line.split('AZU_I18N::', 1)[1].rstrip('\n')
            body = re.split(r'\tUID:', body, 1)[0]
            for s in body.split('\t'):
                s = s.strip()
                if not s:
                    continue
                counter[s] += 1
                if s not in first:
                    first[s] = ts
                last[s] = ts
    return n_lines


def main(argv):
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    logs = []
    hot_path = None
    seen_path = None
    out_path = None
    top = 60
    i = 1
    while i < len(argv):
        a = argv[i]
        if a == '--hot':
            hot_path = argv[i + 1]; i += 2
        elif a == '--seen':
            seen_path = argv[i + 1]; i += 2
        elif a == '--out':
            out_path = argv[i + 1]; i += 2
        elif a == '--top':
            top = int(argv[i + 1]); i += 2
        else:
            logs.append(a); i += 1

    here = os.path.dirname(os.path.abspath(__file__))
    if not hot_path:
        hot_path = os.path.join(here, '..', 'run', 'i18n_live.json')
    if not seen_path:
        seen_path = os.path.join(here, '..', 'run', 'i18n_seen.jsonl')

    hot = {}
    try:
        with io.open(hot_path, 'r', encoding='utf-8') as f:
            hot = json.load(f)
    except Exception as e:
        print('WARN hot load fail: %s' % (e,))

    seen = {}
    try:
        with io.open(seen_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                seen[o.get('text', '')] = o.get('n', 0)
    except Exception as e:
        print('WARN seen load fail: %s' % (e,))

    counter = collections.Counter()
    first = {}
    last = {}
    total_lines = 0
    for p in logs:
        total_lines += parse_log(p, counter, first, last)

    cls_count = collections.Counter()
    rows = []
    for s, n in counter.items():
        c = classify(s)
        cls_count[c] += 1
        if c in ('jp', 'half'):
            rows.append((n, first.get(s, ''), last.get(s, ''), c,
                         'HOT' if s in hot else ('SEEN' if s in seen else '-'), s))

    rows.sort(key=lambda r: (-r[0], r[5]))
    gap = len(rows)
    total_s = len(counter)
    hot_hit = sum(1 for s in counter if s in hot)
    print('=' * 72)
    print('logs=%d   AZU_I18N 行=%d   唯一串=%d   热表命中=%d (%.1f%%)   gap=%d'
          % (len(logs), total_lines, total_s, hot_hit, 100.0 * hot_hit / max(1, total_s), gap))
    for k in ('translated', 'half', 'jp', 'plain', 'meta'):
        print('  %-11s %d' % (k, cls_count.get(k, 0)))
    hot_gap = sum(1 for r in rows if r[4] == 'HOT')
    print('  其中 HOT（热表有 key 但屏上仍是日文/半翻）: %d' % hot_gap)
    print('=' * 72)
    print('%5s  %-12s %-12s %-5s %-4s  %s' % ('n', 'first', 'last', 'cls', 'src', 'text'))
    for r in rows[:top]:
        print('%5d  %-12s %-12s %-5s %-4s  %s' % r)

    if out_path:
        with io.open(out_path, 'w', encoding='utf-8') as f:
            f.write('n\tfirst\tlast\tcls\tsrc\ttext\n')
            for r in rows:
                f.write('%d\t%s\t%s\t%s\t%s\t%s\n' % r)
        print('out=%s rows=%d' % (out_path, len(rows)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
