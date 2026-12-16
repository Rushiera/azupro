"""按 key 带统计（总数 / 含假名 / 长假名≥30B），并给每带长假名样例。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_key_bands.py <file> [--band 50000] [--minlen 30] [--samples 2]
"""
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import VPool  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def has_kana(s):
    for ch in s:
        o = ord(ch)
        if 0x3040 <= o <= 0x30FF or 0x31F0 <= o <= 0x31FF:
            return True
    return False


def main():
    args = sys.argv[1:]
    path = args[0]
    band = 50000
    minlen = 30
    samples = 2
    if '--band' in args:
        band = int(args[args.index('--band') + 1])
    if '--minlen' in args:
        minlen = int(args[args.index('--minlen') + 1])
    if '--samples' in args:
        samples = int(args[args.index('--samples') + 1])
    p = VPool(path)
    stats = {}
    for key, off, s in p.iter_strings():
        b = key // band
        rec = stats.get(b)
        if rec is None:
            rec = stats[b] = [0, 0, 0, []]
        rec[0] += 1
        kana = has_kana(s)
        if kana:
            rec[1] += 1
        ln = len(s.encode('utf-8'))
        if kana and ln >= minlen:
            rec[2] += 1
            if len(rec[3]) < samples:
                rec[3].append((key, s[:60]))
    print('band=%d minlen=%d' % (band, minlen))
    print('%-14s %7s %7s %9s  %s' % ('key_range', 'n', 'kana', 'long_kana', 'samples'))
    for b in sorted(stats):
        n, kana, longk, ss = stats[b]
        if n == 0:
            continue
        print('%-14s %7d %7d %9d  %s' % ('%d-%d' % (b * band, (b + 1) * band - 1), n, kana, longk,
                                          ' | '.join(repr(x[1]) for x in ss)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
