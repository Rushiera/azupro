"""按 plain 偏移 dump u32 / hex / ascii（固定 4 KB 块相位的 VPool）。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_u32_dump.py <file> <plain_off> [--count N]
"""
import struct
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import VPool  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def main():
    path = sys.argv[1]
    off = int(sys.argv[2], 0)
    count = 32
    if '--count' in sys.argv:
        count = int(sys.argv[sys.argv.index('--count') + 1])
    p = VPool(path)
    plain = p.plain
    print('file=%s size=%d plain=%d hdr=%s' % (path, p.size, len(plain), p.hdr()))
    print('plain_off=%d (file %d)' % (off, off + 4120))
    for i in range(count):
        q = off + i * 4
        if q + 4 > len(plain):
            break
        v = struct.unpack_from('<I', plain, q)[0]
        print('  +%-6d %-12d 0x%08x' % (i * 4, v, v))
    return 0


if __name__ == '__main__':
    sys.exit(main())
