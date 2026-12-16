"""列出指定 file offset 区间内的字符串（只读）。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_pool_dump.py --from 117000000 --to 118000000 [--maxlen 40] [--pure-cn] [--limit 200]
"""
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_patch import Pool  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

args = {'from': 0, 'to': 1 << 40, 'maxlen': 60, 'limit': 200, 'pure_cn': False}
for a in sys.argv[1:]:
    if a == '--pure-cn':
        args['pure_cn'] = True
    elif a.startswith('--'):
        k, _, v = a[2:].partition('=')
        if k in args:
            args[k] = int(v) if k != 'pure_cn' else v


def has_kana(s):
    return any(0x3040 <= ord(c) <= 0x30FF or 0x31F0 <= ord(c) <= 0x31FF for c in s)


def has_han(s):
    return any(0x3400 <= ord(c) <= 0x9FFF or 0xF900 <= ord(c) <= 0xFAFF for c in s)


def main():
    pool = Pool()
    out = []
    n = 0
    for off, ln, b in pool.iter_strings():
        if off < args['from'] or off >= args['to']:
            continue
        n += 1
        if ln > args['maxlen']:
            continue
        try:
            s = b.decode('utf-8')
        except UnicodeDecodeError:
            continue
        if args['pure_cn'] and (has_kana(s) or not has_han(s)):
            continue
        out.append((off, ln, s))
    out.sort()
    print('in_range=%d shown=%d' % (n, min(len(out), args['limit'])))
    for off, ln, s in out[:args['limit']]:
        print('%d\t%d\t%s' % (off, ln, s))
    return 0


if __name__ == '__main__':
    sys.exit(main())
