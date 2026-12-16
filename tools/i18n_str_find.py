"""按子串找整串：打印 key / off / len / 全文（可同时给出哈希表里的 u64）。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_str_find.py <file> <substr> [substr2 ...] [--limit 5]
"""
import struct
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import VPool, BASE  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def main():
    args = sys.argv[1:]
    limit = 5
    if '--limit' in args:
        limit = int(args[args.index('--limit') + 1])
        args = args[:args.index('--limit')] + args[args.index('--limit') + 2:]
    path = args[0]
    needles = args[1:]
    p = VPool(path)
    h = p.hdr()
    total, start, ostart, hstart, buckets, nstrings = h
    plain = p.plain
    by_key = {}
    base = ostart - BASE
    hi = start + total
    for i in range(buckets):
        off = struct.unpack_from('<I', plain, base + i * 4)[0]
        if not (hstart <= off < hi):
            continue
        rel = off - BASE
        n = struct.unpack_from('<I', plain, rel)[0]
        if n > 64:
            continue
        q = rel + 4
        for _ in range(n):
            hv, key = struct.unpack_from('<QI', plain, q)
            q += 12
            by_key[key] = hv
    for needle in needles:
        print('needle=%r' % needle)
        shown = 0
        for key, off, s in p.iter_strings():
            if needle in s:
                hv = by_key.get(key)
                print('  key=%-9d off=%-11d len=%-5d hash=%s %r'
                      % (key, off, len(s.encode('utf-8')), ('0x%016x' % hv) if hv else 'NONE', s[:200]))
                shown += 1
                if shown >= limit:
                    break
        print('  shown=%d' % shown)
    return 0


if __name__ == '__main__':
    sys.exit(main())
