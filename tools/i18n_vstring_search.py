"""只读：在 3075915 的 vstring 容器里搜句子（4096 块大整数 XOR，纯 stdlib）。

用法：
  py-run workspace:azupro/raw/azupro/tools/i18n_vstring_search.py --needles <utf8文件>
"""
import os
import sys

from Crypto.Cipher import AES

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

LOCAL = r'D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_base_package\sgxxa7se87k97fk2wumbma.r'
KEY = bytes.fromhex('c622794f63860f3c6e18132e2f08892aff235ae89110595c1f1e3092c81cf297')
IV = bytes.fromhex('9774562a1898c9f71b4a3a0af29edfeb')
BASE = 4120
BLK = 4096


def main():
    needles = []
    if '--needles' in sys.argv:
        p = sys.argv[sys.argv.index('--needles') + 1]
        needles = [x.strip() for x in open(p, encoding='utf-8').read().split('\n') if x.strip()]
    if not needles:
        print('need --needles <file>')
        return 2
    f = open(LOCAL, 'rb')
    head = f.read(BASE + 4096)
    pt = AES.new(KEY, AES.MODE_CBC, IV).decrypt(head[8:8 + 4112])
    keys = pt[:4096]
    size = os.path.getsize(LOCAL)
    start, end = 37_000_272, size - BASE
    start = start & ~(BLK - 1)
    step = 4 << 20
    print('=== 3075915 vstring  content=%d scan=%d..%d needles=%d' % (end, start, end, len(needles)))
    remaining = {n: n.encode('utf-8') for n in needles}
    cache = {}
    p = start
    while p < end:
        n = min(step, end - p)
        n = n & ~(BLK - 1)
        if n <= 0:
            break
        f.seek(BASE + p)
        data = f.read(n)
        m = bytearray(n)
        for off in range(0, n, BLK):
            q = BASE + p + off
            k1 = keys[(q >> 12) & 0xFF]
            s = (q + k1) & 0xFFF
            mask = cache.get(s)
            if mask is None:
                mask = keys[s:] + keys[:s]
                cache[s] = mask
            m[off:off + BLK] = mask
        out = (int.from_bytes(data, 'little') ^ int.from_bytes(bytes(m), 'little')).to_bytes(n, 'little')
        for name, nb in list(remaining.items()):
            if nb is None:
                continue
            h = out.find(nb)
            if h >= 0:
                print('  HIT %r @content~%d ctx=%r' % (name, p + h, out[max(0, h - 24):h + len(nb) + 24]))
                remaining[name] = None
        if all(v is None for v in remaining.values()):
            break
        p += n
    for name, nb in remaining.items():
        if nb is not None:
            print('  miss %r' % name)
    return 0


if __name__ == '__main__':
    sys.exit(main())
