"""静态：在池内容里找 64 位文本 id（u64 LE/BE），并看邻域是否指向另一串。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_id_probe.py 345371643259915264 [345371643259915776]
"""
import struct
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_patch import Pool, BASE  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def main():
    ids = [int(x) for x in sys.argv[1:]] or [345371643259915264]
    pool = Pool()
    plain = pool.plain
    n = len(plain)

    def at(off):
        rel = off - BASE
        if rel < 0 or rel + 4 >= n:
            return None
        ln = struct.unpack_from('<I', plain, rel)[0]
        if 0 < ln < 20000 and rel + 4 + ln <= n:
            try:
                return plain[rel + 4:rel + 4 + ln].decode('utf-8')
            except UnicodeDecodeError:
                return None
        return None

    for v in ids:
        for label, pat in (('LE', struct.pack('<Q', v)), ('BE', struct.pack('>Q', v))):
            pos = []
            start = 0
            while True:
                i = plain.find(pat, start)
                if i < 0:
                    break
                pos.append(i)
                start = i + 1
                if len(pos) >= 8:
                    break
            print('id=%d %s hits=%d file=%s' % (v, label, len(pos), [BASE + p for p in pos]))
            for p in pos[:4]:
                ctx = plain[max(0, p - 16):p + 24]
                near = []
                for delta in (-8, 8, 16, -12, 12, 20):
                    q = p + delta
                    if 0 <= q + 4 <= n:
                        val = struct.unpack_from('<I', plain, q)[0]
                        near.append((delta, val, (at(val) or '')[:24]))
                print('   ctx=%s' % ctx.hex(' '))
                for d, val, s in near:
                    print('     +%-4d u32=%-12d %r' % (d, val, s))
    return 0


if __name__ == '__main__':
    sys.exit(main())
