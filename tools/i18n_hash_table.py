"""vstring 哈希表解析（VStringHashWR）：bucket[] → chain[count][(u64 hash, u32 key)]。

布局（按头部字段求，实测 sgxxa7）：
  content[0:24] = (totalBytes, startPosition=4120, offsetStartPosition=4144,
                   hashStartPosition, bucketsCount, stringsCount)
  bucket 数组 @ offsetStartPosition：u32 × bucketsCount，值 = 文件偏移（0 = 空）
  chain @ 该偏移：u32 count，随后 count × [u64 hash LE][u32 stringKey]

🔴 用 i18n_vstring_unappend.VPool（已修 4 KB 块相位）——旧 Pool 在 mod 4096∈[0,23] 有 24 B 错位。

用法：
  py-run i18n_hash_table.py <file> stat
  py-run i18n_hash_table.py <file> key <stringKey> [key2 ...]
  py-run i18n_hash_table.py <file> hash <u64 十进制或 0x…>
  py-run i18n_hash_table.py <file> probe <候选字符串>        # FNV-1a 64 等候选函数对比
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


class HashTable(object):
    def __init__(self, path):
        self.pool = VPool(path)
        h = self.pool.hdr()
        self.total, self.start, self.ostart, self.hstart, self.buckets, self.nstrings = h
        self.plain = self.pool.plain
        self.by_key = {}
        self.by_hash = {}
        self.entries = 0
        self.bad_buckets = 0
        self._parse()

    def _parse(self):
        base = self.ostart - BASE
        hi = self.start + self.total
        limit = len(self.plain)
        for i in range(self.buckets):
            off = struct.unpack_from('<I', self.plain, base + i * 4)[0]
            if off == 0:
                continue
            if not (self.hstart <= off < hi):
                self.bad_buckets += 1
                continue
            rel = off - BASE
            n = struct.unpack_from('<I', self.plain, rel)[0]
            if n > 64:
                self.bad_buckets += 1
                continue
            p = rel + 4
            if p + n * 12 > limit:
                self.bad_buckets += 1
                continue
            for _ in range(n):
                hv, key = struct.unpack_from('<QI', self.plain, p)
                p += 12
                self.entries += 1
                self.by_key[key] = hv
                self.by_hash.setdefault(hv, []).append(key)

    def key_of(self, hv):
        return self.by_hash.get(hv)


def main():
    path = sys.argv[1]
    cmd = sys.argv[2] if len(sys.argv) > 2 else 'stat'
    t = HashTable(path)
    if cmd == 'stat':
        keys = list(t.by_key)
        print('buckets=%d entries=%d unique_keys=%d unique_hashes=%d bad_buckets=%d key_min=%d key_max=%d'
              % (t.buckets, t.entries, len(t.by_key), len(t.by_hash), t.bad_buckets, min(keys), max(keys)))
        return 0
    if cmd == 'key':
        for k in [int(x) for x in sys.argv[3:]]:
            hv = t.by_key.get(k)
            print('key=%-9d hash=%s' % (k, ('%d 0x%016x' % (hv, hv)) if hv is not None else 'NOT_FOUND'))
        return 0
    if cmd == 'hash':
        for x in sys.argv[3:]:
            hv = int(x, 0)
            print('hash=%d 0x%016x -> keys=%s' % (hv, hv, t.key_of(hv)))
        return 0
    if cmd == 'probe':
        for s in sys.argv[3:]:
            b = s.encode('utf-8')
            print('candidate=%r' % s)
            for name, fn in (('fnv1a64', fnv1a64), ('fnv164', fnv164), ('djb2_64', djb2_64)):
                hv = fn(b)
                print('  %-8s %d 0x%016x keys=%s' % (name, hv, hv, t.key_of(hv)))
        return 0
    print('usage: stat | key <k...> | hash <h...> | probe <s...>')
    return 2


if __name__ == '__main__':
    sys.exit(main())
