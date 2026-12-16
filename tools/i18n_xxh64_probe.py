"""xxHash64 纯 Python 实现 + 候选对比（用于判断 vstring 哈希表的 hash 函数）。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_xxh64_probe.py <string> <target_u64>
"""
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

M = 0xFFFFFFFFFFFFFFFF
P1 = 11400714785074694791
P2 = 14029467366897019727
P3 = 1609587929392839161
P4 = 9650029242287828579
P5 = 2870177450012600261


def rotl(x, r):
    return ((x << r) | (x >> (64 - r))) & M


def rnd(acc, inp):
    acc = (acc + inp * P2) & M
    acc = rotl(acc, 31)
    return (acc * P1) & M


def merge(acc, v):
    acc ^= rnd(0, v)
    return (acc * P1 + P4) & M


def xxh64(data, seed=0):
    n = len(data)
    i = 0
    if n >= 32:
        v1 = (seed + P1 + P2) & M
        v2 = (seed + P2) & M
        v3 = seed & M
        v4 = (seed - P1) & M
        while i <= n - 32:
            v1 = rnd(v1, int.from_bytes(data[i:i + 8], 'little'))
            v2 = rnd(v2, int.from_bytes(data[i + 8:i + 16], 'little'))
            v3 = rnd(v3, int.from_bytes(data[i + 16:i + 24], 'little'))
            v4 = rnd(v4, int.from_bytes(data[i + 24:i + 32], 'little'))
            i += 32
        h = (rotl(v1, 1) + rotl(v2, 7) + rotl(v3, 12) + rotl(v4, 18)) & M
        h = merge(h, v1)
        h = merge(h, v2)
        h = merge(h, v3)
        h = merge(h, v4)
    else:
        h = (seed + P5) & M
    h = (h + n) & M
    while i <= n - 8:
        k1 = rnd(0, int.from_bytes(data[i:i + 8], 'little'))
        h ^= k1
        h = (rotl(h, 27) * P1 + P4) & M
        i += 8
    if i <= n - 4:
        h ^= (int.from_bytes(data[i:i + 4], 'little') * P1) & M
        h = (rotl(h, 23) * P2 + P3) & M
        i += 4
    while i < n:
        h ^= (data[i] * P5) & M
        h = (rotl(h, 11) * P1) & M
        i += 1
    h ^= h >> 33
    h = (h * P2) & M
    h ^= h >> 29
    h = (h * P3) & M
    h ^= h >> 32
    return h


def main():
    s = sys.argv[1]
    target = int(sys.argv[2], 0)
    b8 = s.encode('utf-8')
    b16 = s.encode('utf-16-le')
    for name, b in (('utf8', b8), ('utf16le', b16)):
        for seed in (0, 1, 0x9E3779B1, 0xCBF29CE484222325):
            h = xxh64(b, seed)
            print('xxh64/%-8s seed=0x%x -> 0x%016x %s' % (name, seed, h, '<== MATCH' if h == target else ''))
    print('target=0x%016x' % target)
    return 0


if __name__ == '__main__':
    sys.exit(main())
