"""扫描 vstring 哈希表的 bucket 数组（只读诊断）。

用法：py-run i18n_hash_scan.py <file>
输出：bucket 值分布（0 / 区间内 / 越界），越界样例，链头 count 分布。
"""
import struct
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_pool_align import Pool, BASE  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def main():
    path = sys.argv[1]
    p = Pool(path)
    h = p.hdr()
    total, start, ostart, hstart, buckets, nstrings = h
    plain = p.plain
    size = len(plain)
    print('hdr=%s size=%d' % (h, size))
    base = ostart - BASE
    lo, hi = hstart, start + total
    zero = inrange = below = above = 0
    bad = []
    vals = []
    for i in range(buckets):
        v = struct.unpack_from('<I', plain, base + i * 4)[0]
        vals.append(v)
        if v == 0:
            zero += 1
        elif lo <= v < hi:
            inrange += 1
        elif v < lo:
            below += 1
            if len(bad) < 12:
                bad.append((i, v, 'below'))
        else:
            above += 1
            if len(bad) < 12:
                bad.append((i, v, 'above'))
    print('buckets=%d zero=%d inrange=%d below=%d above=%d' % (buckets, zero, inrange, below, above))
    for i, v, tag in bad:
        print('  bad bucket[%d]=%d (%s)' % (i, v, tag))
    # 链头 count 分布（仅区间内）
    cnt_hist = {}
    for i in range(min(buckets, len(vals))):
        v = vals[i]
        if lo <= v < hi:
            rel = v - BASE
            if rel + 4 <= size:
                n = struct.unpack_from('<I', plain, rel)[0]
                cnt_hist[n] = cnt_hist.get(n, 0) + 1
    items = sorted(cnt_hist.items())
    print('chain_count_hist (top 15): %s' % items[:15])
    print('chain_count_max=%s' % (items[-1] if items else None))
    return 0


if __name__ == '__main__':
    sys.exit(main())
