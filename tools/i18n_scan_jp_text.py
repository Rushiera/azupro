"""解密任意 MMap 家族 .r 的 content，扫「日文 UTF-8」样本（只读）。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_scan_jp_text.py <file> [--limit 20]
"""
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
import i18n_vstring_patch as P  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

HIRA = b'\xe3\x81'
KATA = b'\xe3\x82'


def main():
    path = sys.argv[1]
    limit = 20
    if '--limit' in sys.argv:
        limit = int(sys.argv[sys.argv.index('--limit') + 1])
    P.LOCAL = path
    pool = P.Pool()
    plain = bytes(pool.plain)
    print('file=%s content=%d' % (path, len(plain)))
    hits = 0
    shown = 0
    i = 0
    n = len(plain)
    while i < n - 3:
        b3 = plain[i:i + 2]
        if b3 == HIRA or b3 == KATA:
            s = i
            while s > 0 and plain[s - 1] >= 0x20 and plain[s - 1] < 0x80 or (s > 0 and plain[s - 1] >= 0xE0):
                s -= 1
            e = i
            while e < n and (plain[e] >= 0x20 or plain[e] >= 0x80) and plain[e] != 0:
                e += 1
            try:
                txt = plain[s:e].decode('utf-8')
            except UnicodeDecodeError:
                i += 3
                continue
            hits += 1
            if shown < limit and len(txt) <= 80:
                print('  @%-11d %r' % (i, txt))
                shown += 1
            i = e if e > i else i + 3
        else:
            i += 1
    print('kana_runs=%d shown=%d' % (hits, shown))
    return 0


if __name__ == '__main__':
    sys.exit(main())
