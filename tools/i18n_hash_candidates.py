"""哈希函数候选对比：给定字符串与其在 vstring 哈希表里的 u64，试多种算法。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_hash_candidates.py <string> <target_u64> [更多 string:target ...]
"""
import hashlib
import struct
import sys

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
    args = sys.argv[1:]
    pairs = []
    i = 0
    while i + 1 < len(args):
        pairs.append((args[i], int(args[i + 1], 0)))
        i += 2
    try:
        import xxhash
        have_xx = True
    except Exception:
        have_xx = False
    try:
        import mmh3
        have_mmh3 = True
    except Exception:
        have_mmh3 = False
    print('xxhash=%s mmh3=%s' % (have_xx, have_mmh3))
    for s, target in pairs:
        b8 = s.encode('utf-8')
        b16 = s.encode('utf-16-le')
        cands = []
        cands.append(('fnv1a64/utf8', fnv1a64(b8)))
        cands.append(('fnv164/utf8', fnv164(b8)))
        cands.append(('djb2/utf8', djb2_64(b8)))
        cands.append(('fnv1a64/utf16le', fnv1a64(b16)))
        cands.append(('fnv164/utf16le', fnv164(b16)))
        cands.append(('djb2/utf16le', djb2_64(b16)))
        if have_xx:
            cands.append(('xxh64/utf8', xxhash.xxh64(b8).intdigest()))
            cands.append(('xxh64/utf16le', xxhash.xxh64(b16).intdigest()))
            cands.append(('xxh3_64/utf8', xxhash.xxh3_64(b8).intdigest()))
        if have_mmh3:
            cands.append(('mmh3_x64_128a_lo', mmh3.hash64(b8, signed=False)[0]))
            cands.append(('mmh3_x64_128a_hi', mmh3.hash64(b8, signed=False)[1]))
        for name, h in (('sha256', hashlib.sha256), ('md5', hashlib.md5), ('blake2b8', None)):
            if h is None:
                d = hashlib.blake2b(b8, digest_size=8).digest()
            else:
                d = h(b8).digest()[:8]
            cands.append((name + '/first8le', int.from_bytes(d, 'little')))
            cands.append((name + '/first8be', int.from_bytes(d, 'big')))
        print('\nstring=%r target=0x%016x' % (s, target))
        for name, h in cands:
            mark = '  <== MATCH' if h == target else ''
            print('  %-18s 0x%016x%s' % (name, h, mark))
    return 0


if __name__ == '__main__':
    sys.exit(main())
