"""vstring 快照几何对比探针（#167 取证）。只读。

对给定若干容器文件输出：
  size / HDR / VSWR / geom / key1504838 的 offset 与 lenfield / 该 offset 处 48 B hex
  / 文件尾 64 B hex

用法：py-run k237_probe_snap.py [file ...]  （缺省 = 当前 + 四个快照）
"""
import os
import struct
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import BASE, CUR, SNAP_DIR, VPool  # noqa: E402

DEFAULT = [
    CUR,
    os.path.join(SNAP_DIR, 'cur_20261210-061205.r'),
    os.path.join(SNAP_DIR, 'cur_20261210-060809.r'),
    os.path.join(SNAP_DIR, 'cur_20261210_001757.r'),
    os.path.join(SNAP_DIR, 'sgxxa7se87k97fk2wumbma.r'),
]

KEY = 1504838


def hexdump(b, n=48):
    return ' '.join('%02x' % x for x in b[:n])


def main():
    files = sys.argv[1:] or DEFAULT
    for p in files:
        if not os.path.exists(p):
            print('MISS|%s' % p)
            continue
        v = VPool(p)
        h = v.hdr()
        w = v.vswr()
        ob, sb, n = v.geom()
        lt = len(v.plain)
        off = struct.unpack_from('<I', v.plain, ob + KEY * 4)[0]
        rel = off - BASE
        lf = struct.unpack_from('<I', v.plain, rel)[0] if 0 <= rel + 4 <= lt else -1
        tail = lt - rel
        print('%s\n  size=%d plain=%d hdr=%r vswr=%r n=%d' % (
            os.path.basename(p), os.path.getsize(p), lt, h, w, n))
        print('  key%d off=%d rel=%d lenfield=%d tail_left=%d' % (KEY, off, rel, lf, tail))
        if 0 <= rel < lt:
            print('  at_off[48]=%s' % hexdump(v.plain[rel:rel + 48]))
            print('  at_off-8[8]=%s' % hexdump(v.plain[max(0, rel - 8):rel]))
        print('  tail64=%s' % hexdump(v.plain[-64:], 64))
    return 0


if __name__ == '__main__':
    sys.exit(main())
