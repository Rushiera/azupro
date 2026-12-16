"""解析 VString key → 字符串（按头部几何；key = offset 表下标，0 起）。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_key_resolve.py <池文件> <key1> [key2 ...]
判据：打印 key / off / len / 字符串；NOT_FOUND 表示该 key 无有效串。
"""
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_pool_align import Pool  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def main():
    path = sys.argv[1]
    keys = [int(x) for x in sys.argv[2:]]
    p = Pool(path)
    print('hdr=%s' % (p.hdr(),))
    print('vswr=%s' % (p.vswr(),))
    print('geom=%s' % (p.geom(),))
    want = set(keys)
    found = {}
    for key, off, ln, b in p.iter_strings():
        if key in want:
            found[key] = (off, ln, b.decode('utf-8', 'replace'))
    for k in keys:
        if k in found:
            off, ln, s = found[k]
            print('#%-9d off=%-11d len=%-5d %r' % (k, off, ln, s[:160]))
        else:
            print('#%-9d NOT_FOUND' % k)
    return 0


if __name__ == '__main__':
    sys.exit(main())
