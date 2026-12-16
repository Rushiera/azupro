"""列出池内「含假名、未带（中文）括号、长度 ≤ maxlen」的字符串（只读）。

用法：
  py-run workspace:azupro/raw/azupro/tools/i18n_jp_pending.py [--from=120000000] [--to=129547005]
        [--maxlen=40] [--out=...] [--limit=40]
输出：out 文件每行 `文本<TAB>file offset<TAB>len`（按长度升序）；stdout 给计数与样例。
"""
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_patch import Pool  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

opt = {'from': 0, 'to': 1 << 40, 'maxlen': 40, 'out': '', 'limit': 40}
for a in sys.argv[1:]:
    if a.startswith('--'):
        k, _, v = a[2:].partition('=')
        if k in ('from', 'to', 'maxlen', 'limit'):
            opt[k] = int(v)
        elif k == 'out':
            opt['out'] = v


def has_kana(s):
    return any(0x3040 <= ord(c) <= 0x30FF or 0x31F0 <= ord(c) <= 0x31FF for c in s)


def main():
    pool = Pool()
    rows = []
    for off, ln, b in pool.iter_strings():
        if off < opt['from'] or off >= opt['to'] or ln > opt['maxlen']:
            continue
        try:
            s = b.decode('utf-8')
        except UnicodeDecodeError:
            continue
        if not has_kana(s) or '（' in s or '\n' in s or '\t' in s:
            continue
        rows.append((ln, off, s))
    rows.sort()
    print('pending=%d (range %d..%d, maxlen=%d)' % (len(rows), opt['from'], opt['to'], opt['maxlen']))
    for ln, off, s in rows[:opt['limit']]:
        print('%d\t%d\t%s' % (ln, off, s))
    if opt['out']:
        with open(opt['out'], 'w', encoding='utf-8') as f:
            for ln, off, s in rows:
                f.write('%s\t%d\t%d\n' % (s, off, ln))
        print('out|%s|%d' % (opt['out'], len(rows)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
