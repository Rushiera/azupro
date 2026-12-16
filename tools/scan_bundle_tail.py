"""在 .r 文件尾部（UnityFS 目录区）按字节搜关键词——找 vstring.bytes 之类的裸资源名。

用法：
  py-run workspace:azupro/raw/azupro/tools/scan_bundle_tail.py --pkg default_package --needles vstring,text_data,lang --tail 131072
判据：命中 = (文件, 偏移, 上下文 48 B)；只读。
"""
import os
import sys

ROOT = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res'

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def main():
    pkg = 'default_package'
    needles = ['vstring', 'text_data', 'story_text']
    tail = 131072
    args = sys.argv[1:]
    if '--pkg' in args:
        pkg = args[args.index('--pkg') + 1]
    if '--needles' in args:
        needles = args[args.index('--needles') + 1].split(',')
    if '--tail' in args:
        tail = int(args[args.index('--tail') + 1])
    nbs = [(n, n.lower().encode()) for n in needles]
    d = os.path.join(ROOT, pkg)
    files = []
    with os.scandir(d) as it:
        for e in it:
            if e.is_file() and e.name.endswith('.r'):
                files.append((e.stat().st_size, e.path, e.name))
    files.sort(reverse=True)
    print('pkg=%s files=%d tail=%d needles=%s' % (pkg, len(files), tail, needles))
    hits = {}
    scanned = 0
    for size, path, name in files:
        take = min(tail, size)
        try:
            with open(path, 'rb') as f:
                if size > take:
                    f.seek(size - take)
                buf = f.read(take)
        except Exception:
            continue
        scanned += 1
        low = buf.lower()
        for label, nb in nbs:
            i = low.find(nb)
            if i >= 0:
                hits.setdefault(label, []).append((name, size, size - take + i,
                                                  buf[max(0, i - 24):i + 48]))
    print('scanned=%d' % scanned)
    for label, arr in hits.items():
        print('== %s hits=%d' % (label, len(arr)))
        for name, size, off, ctx in arr[:12]:
            print('   %-28s size=%-11d off=%-10d %r' % (name, size, off, ctx[:72]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
