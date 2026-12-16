"""按字符串反查：key → 哈希表里的 u64 → 与候选哈希函数对比。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_hash_probe2.py <file> <string> [string2 ...]
"""
import struct
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import VPool, BASE  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def fnv1a64(b):
    h = 0xcbf29ce484222325
    for c in b:
        h ^= c
        h = (h * 0x100000001b3) & 0xFFFFFFFFFFFFFFFF
    return h


def fnv164(b):
    h = 0xcbf29ce484222325
    for c in b:
        h = (h * 0x100000001b3) & 0xFFFFFFFFFFFFFFFF
        h ^= c
    return h


def djb2_64(b):
    h = 5381
    for c in b:
        h = ((h * 33) + c) & 0xFFFFFFFFFFFFFFFF
    return h


def main():
    path = sys.argv[1]
    needles = sys.argv[2:]
    p = VPool(path)
    h = p.hdr()
    total, start, ostart, hstart, buckets, nstrings = h
    plain = p.plain
    # 哈希表：key -> hash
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
    # 找串
    want = {s.encode('utf-8'): s for s in needles}
    found = {s: [] for s in needles}
    for key, off, s in p.iter_strings():
        b = s.encode('utf-8')
        if b in want:
            found[want[b]].append((key, off))
    for s in needles:
        print('string=%r hits=%d' % (s, len(found[s])))
        for key, off in found[s][:8]:
            hv = by_key.get(key)
            print('  key=%-9d off=%-11d table_hash=%s' % (key, off, ('0x%016x' % hv) if hv else 'NONE'))
        b = s.encode('utf-8')
        for name, fn in (('fnv1a64', fnv1a64), ('fnv164', fnv164), ('djb2_64', djb2_64)):
            print('  cand %-8s 0x%016x' % (name, fn(b)))
        for extra, tag in ((b'\x00', 'nul'), (b'\x00\x00', 'nul2')):
            print('  cand fnv1a+%-4s 0x%016x' % (tag, fnv1a64(b + extra)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
