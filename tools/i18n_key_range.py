"""按 key 区间 dump 字符串（含空串标注），看局部结构。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_key_range.py <file> <startKey> <endKey>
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
    path = sys.argv[1]
    k0 = int(sys.argv[2])
    k1 = int(sys.argv[3])
    p = VPool(path)
    obase, _, n = p.geom()
    plain = p.plain
    for key in range(k0, min(k1, n)):
        off = struct.unpack_from('<I', plain, obase + key * 4)[0]
        rel = off - BASE
        if rel < 0 or rel + 4 > len(plain):
            print('#%-9d <bad off %d>' % (key, off))
            continue
        ln = struct.unpack_from('<I', plain, rel)[0]
        if ln == 0 or ln > 8192 or rel + 4 + ln > len(plain):
            print('#%-9d <invalid len %d off %d>' % (key, ln, off))
            continue
        s = plain[rel + 4:rel + 4 + ln].decode('utf-8', 'replace')
        print('#%-9d off=%-11d len=%-5d %r' % (key, off, ln, s[:160]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
