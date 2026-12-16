"""按体积找同类文件并打印头部（只读）。

用法：py-run workspace:azupro/raw/azupro/tools/find_by_size.py --pkg raw_streaming_package --size 28840170 --tol 0.15 [--head 48]
"""
import os
import sys

ROOT = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res'

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def main():
    args = sys.argv[1:]
    pkg = 'raw_streaming_package'
    size = 0
    tol = 0.15
    head = 48
    for i, a in enumerate(args):
        if a == '--pkg':
            pkg = args[i + 1]
        elif a == '--size':
            size = int(args[i + 1])
        elif a == '--tol':
            tol = float(args[i + 1])
        elif a == '--head':
            head = int(args[i + 1])
    d = os.path.join(ROOT, pkg)
    lo, hi = size * (1 - tol), size * (1 + tol)
    hits = []
    with os.scandir(d) as it:
        for e in it:
            if e.is_file() and e.name.endswith('.r'):
                s = e.stat().st_size
                if lo <= s <= hi:
                    hits.append((abs(s - size), s, e.path, e.name))
    hits.sort()
    print('pkg=%s size=%d tol=%.2f hits=%d' % (pkg, size, tol, len(hits)))
    for delta, s, p, name in hits[:12]:
        with open(p, 'rb') as f:
            buf = f.read(head)
        print('  %-28s size=%-11d delta=%-8d head=%s' % (name, s, delta, buf[:head].hex(' ')))
    return 0


if __name__ == '__main__':
    sys.exit(main())
