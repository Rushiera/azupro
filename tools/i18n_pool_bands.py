"""池内「含假名、未带（中文）」串的分布矩阵（长度带 × 偏移带），只读。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_pool_bands.py
"""
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_patch import Pool  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

LEN_BANDS = [(0, 12), (13, 18), (19, 24), (25, 30), (31, 45), (46, 90), (91, 100000)]
OFF_BANDS = [(0, 100000000), (100000000, 118000000), (118000000, 121000000),
             (121000000, 123000000), (123000000, 126000000), (126000000, 130000000)]


def has_kana(s):
    return any(0x3040 <= ord(c) <= 0x30FF or 0x31F0 <= ord(c) <= 0x31FF for c in s)


def main():
    pool = Pool()
    m = [[0] * len(OFF_BANDS) for _ in LEN_BANDS]
    total = 0
    for off, ln, b in pool.iter_strings():
        if ln > 200:
            continue
        try:
            s = b.decode('utf-8')
        except UnicodeDecodeError:
            continue
        if '（' in s or not has_kana(s):
            continue
        if '\n' in s:
            continue
        total += 1
        for i, (lo, hi) in enumerate(LEN_BANDS):
            if lo <= ln <= hi:
                for j, (a, b2) in enumerate(OFF_BANDS):
                    if a <= off < b2:
                        m[i][j] += 1
                        break
                break
    head = 'len\\off ' + ' '.join('%9s' % ('%.0fM-%.0fM' % (a / 1e6, b / 1e6)) for a, b in OFF_BANDS)
    print(head)
    for i, (lo, hi) in enumerate(LEN_BANDS):
        print('%-8s ' % ('%d-%d' % (lo, hi)) + ' '.join('%9d' % v for v in m[i]) + '  | %d' % sum(m[i]))
    print('total_pending=%d' % total)
    for j, (a, b) in enumerate(OFF_BANDS):
        print('off %dM-%dM sum=%d' % (a // 1000000, b // 1000000, sum(m[i][j] for i in range(len(LEN_BANDS)))))
    return 0


if __name__ == '__main__':
    sys.exit(main())
