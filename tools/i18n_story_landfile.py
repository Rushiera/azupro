"""把 banddp 产出的 pairs 过滤成「可落池」清单（只读，出文件）。

过滤：① jp 里已带「（…）」的条目（= 此前追加过，跳过避免二次追加）
      ② 中英同一串（无需翻译）
      ③ 空串
用法：py-run workspace:azupro/raw/azupro/tools/i18n_story_landfile.py --pairs _story_pairs_banddp4.txt --out _story_pairs_land.txt
"""
import os
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

OUTDIR = r'D:\Mau\WorkSpace\azupro\raw\azupro\tools'
START_KEY = 1536083


def main():
    a = sys.argv[1:]
    src = a[a.index('--pairs') + 1] if '--pairs' in a else '_story_pairs_banddp4.txt'
    out = a[a.index('--out') + 1] if '--out' in a else '_story_pairs_land.txt'
    idxf = a[a.index('--idx') + 1] if '--idx' in a else ''
    rows = open(os.path.join(OUTDIR, src), encoding='utf-8').read().splitlines()
    idx = []
    if idxf:
        for line in open(os.path.join(OUTDIR, idxf), encoding='utf-8'):
            if line.strip():
                i, j = line.split('\t')
                idx.append(int(i))
    keep = []
    skip_append = skip_same = skip_empty = 0
    for k, line in enumerate(rows):
        if not line.strip():
            continue
        parts = line.split('\t')
        if len(parts) < 2:
            continue
        jp, zh = parts[0], parts[1]
        if not jp.strip() or not zh.strip():
            skip_empty += 1
            continue
        if '（' in jp and '）' in jp:
            skip_append += 1
            continue
        if jp.strip() == zh.strip():
            skip_same += 1
            continue
        keep.append((idx[k] if k < len(idx) else -1, jp, zh))
    op = os.path.join(OUTDIR, out)
    with open(op, 'w', encoding='utf-8', newline='\n') as f:
        for _, jp, zh in keep:
            f.write('%s\t%s\n' % (jp, zh))
    print('src=%s|rows=%d|keep=%d|skip_append=%d|skip_same=%d|skip_empty=%d|out=%s'
          % (src, len(rows), len(keep), skip_append, skip_same, skip_empty, op))
    if idx:
        i0 = [x[0] for x in keep if x[0] >= 0]
        if i0:
            print('index_range=%d..%d' % (min(i0), max(i0)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
