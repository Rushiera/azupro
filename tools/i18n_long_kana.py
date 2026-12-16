"""列出容器内「含假名且较长」的串（判断剧情/道具文本是否在本容器）。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_long_kana.py <file> [--minlen 30] [--limit 20]
"""
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
import i18n_vstring_patch as P  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def has_kana(s):
    return any(0x3040 <= ord(c) <= 0x30FF for c in s)


def main():
    path = sys.argv[1]
    minlen = 30
    limit = 20
    if '--minlen' in sys.argv:
        minlen = int(sys.argv[sys.argv.index('--minlen') + 1])
    if '--limit' in sys.argv:
        limit = int(sys.argv[sys.argv.index('--limit') + 1])
    P.LOCAL = path
    pool = P.Pool()
    n = 0
    shown = 0
    for off, ln, b in pool.iter_strings():
        if ln < minlen:
            continue
        try:
            s = b.decode('utf-8')
        except UnicodeDecodeError:
            continue
        if not has_kana(s):
            continue
        n += 1
        if shown < limit:
            print('  file=%-11d len=%-4d %r' % (off, ln, s[:90]))
            shown += 1
    print('long_kana=%d shown=%d' % (n, shown))
    return 0


if __name__ == '__main__':
    sys.exit(main())
