"""剧情块 dump：把 jp / zh 两个 vstring 容器的 key 区间导成 jsonl（只读），并支持尾部探查。

用途：给带状 DP 提供「行 → 串」的本地副本，避免每次重解 130–140 MB 容器。

用法：
  py-run workspace:azupro/raw/azupro/tools/i18n_story_blockdump.py --peek jp 1558500 1558700
  py-run workspace:azupro/raw/azupro/tools/i18n_story_blockdump.py --peek zh 1728000 1728300
  py-run workspace:azupro/raw/azupro/tools/i18n_story_blockdump.py --dumpj jp 1536083 1559000 _story_block_jp.jsonl
  py-run workspace:azupro/raw/azupro/tools/i18n_story_blockdump.py --dumpj zh 1705758 1733000 _story_block_zh.jsonl

输出 jsonl：每行 {"key": int, "t": 文本或 null}
"""
import json
import os
import sys
import time

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import VPool  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

POOLS = {
    'jp': r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_base_package\sgxxa7se87k97fk2wumbma.r',
    'zh': r'D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\zhcn_patch_r3_3219598\payload\jp_game\.res\raw_base_package\BundleFiles\z5xzl3cg6ao0ilpbzykexg.r',
}
OUTDIR = r'D:\Mau\WorkSpace\azupro\raw\azupro\tools'


def short(s, n=48):
    if s is None:
        return '<None>'
    s = s.replace('\n', '\\n')
    return s if len(s) <= n else s[:n] + '…'


def peek(which, k0, k1):
    t0 = time.time()
    p = VPool(POOLS[which])
    print('load|%s|%.1fs|size=%d' % (which, time.time() - t0, p.size))
    none = 0
    for k in range(k0, k1 + 1):
        s = p.read_key(k)
        if s is None:
            none += 1
            continue
        print('%d\t%r' % (k, short(s, 60)))
    print('peek|range=%d..%d|rows=%d|none=%d' % (k0, k1, k1 - k0 + 1, none))
    return 0


def dump(which, k0, k1, name):
    t0 = time.time()
    p = VPool(POOLS[which])
    print('load|%s|%.1fs|size=%d' % (which, time.time() - t0, p.size))
    out = os.path.join(OUTDIR, name)
    n = 0
    none = 0
    first = []
    last = []
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        for k in range(k0, k1 + 1):
            s = p.read_key(k)
            if s is None:
                none += 1
                continue
            f.write(json.dumps({'key': k, 't': s}, ensure_ascii=False) + '\n')
            n += 1
            if len(first) < 3:
                first.append((k, short(s)))
            last.append((k, short(s)))
            if len(last) > 5:
                last.pop(0)
    print('dump|%s|keys=%d..%d|rows=%d|none=%d|out=%s' % (which, k0, k1, n, none, out))
    for k, s in first:
        print('  first %d %r' % (k, s))
    for k, s in last:
        print('  last  %d %r' % (k, s))
    return 0


def tailj(name, n, head=False):
    path = os.path.join(OUTDIR, name)
    rows = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            if not line.strip():
                continue
            rows.append(json.loads(line))
    print('file=%s|rows=%d' % (path, len(rows)))
    sel = rows[:n] if head else rows[-n:]
    for r in sel:
        print('%d\t%r' % (r['key'], short(r['t'], 60)))
    return 0


def findj(name, needle):
    path = os.path.join(OUTDIR, name)
    n = 0
    with open(path, encoding='utf-8') as f:
        for line in f:
            r = json.loads(line)
            t = r['t'] or ''
            if needle in t:
                print('%d\t%r' % (r['key'], short(t, 60)))
                n += 1
                if n >= 40:
                    print('  ...(超 40 条停止)')
                    break
    print('findj|%s|needle=%r|shown=%d' % (name, needle, n))
    return 0


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return 2
    if a[0] == '--findj':
        return findj(a[1], a[2])
    if a[0] == '--tailj':
        return tailj(a[1], int(a[2]))
    if a[0] == '--headj':
        return tailj(a[1], int(a[2]), head=True)
    if a[0] == '--peek':
        which, k0, k1 = a[1], int(a[2]), int(a[3])
        return peek(which, k0, k1)
    if a[0] == '--dumpj':
        which, k0, k1, name = a[1], int(a[2]), int(a[3]), a[4]
        return dump(which, k0, k1, name)
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main())
