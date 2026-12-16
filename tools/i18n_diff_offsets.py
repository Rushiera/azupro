"""只读：比较两个大文件的差异区间（块级 + 块内逐字节）。"""
import os
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

A = sys.argv[1] if len(sys.argv) > 1 else r'D:\Mau\WorkSpace\azupro\raw\azupro\vendor-backup\vstring_pool\sgxxa7se87k97fk2wumbma.r'
B = sys.argv[2] if len(sys.argv) > 2 else r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_base_package\sgxxa7se87k97fk2wumbma.r'
BLK = 1 << 16

sa, sb = os.path.getsize(A), os.path.getsize(B)
print('A=%d B=%d same_size=%s' % (sa, sb, sa == sb))
fa, fb = open(A, 'rb'), open(B, 'rb')
p = 0
diffs = []
n = min(sa, sb)
while p < n:
    take = min(BLK, n - p)
    a = fa.read(take)
    b = fb.read(take)
    if a != b:
        i = 0
        while i < take:
            if a[i] != b[i]:
                s = i
                while i < take and a[i] != b[i]:
                    i += 1
                diffs.append((p + s, p + i - 1))
            else:
                i += 1
    p += take
print('diff_regions=%d' % len(diffs))
for s, e in diffs[:20]:
    fa.seek(s)
    fb.seek(s)
    ln = min(48, e - s + 1)
    print('  [%d, %d] len=%d\n    A=%s\n    B=%s' % (s, e, e - s + 1,
                                                    fa.read(ln).hex(' '), fb.read(ln).hex(' ')))
