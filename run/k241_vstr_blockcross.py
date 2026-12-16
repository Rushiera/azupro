"""统计「len 字段跨 4 KB 块边界」的合法串头（#167 假设 H1）。

对每个 key：off = offset 表值；mod = off % 4096；
  跨块 = mod ∈ {4093, 4094, 4095} 且 4 B len 合法。
输出：跨块合法项总数 / 列表（key, off, len, 文本前 16 字）/ 非跨块合法项数（对照）。

用法：py-run k241_vstr_blockcross.py [--file <r>] [--list N]
"""
import struct
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import BASE, CUR, VPool  # noqa: E402


def main():
    args = sys.argv[1:]
    path = CUR
    for a in args:
        if a.lower().endswith('.r') and not a.startswith('--'):
            path = a
    nlist = 40
    if '--list' in args:
        nlist = int(args[args.index('--list') + 1])

    v = VPool(path)
    ob, sb, n = v.geom()
    lt = len(v.plain)
    plain = v.plain
    cross = []
    ok = 0
    for k in range(n):
        o = struct.unpack_from('<I', plain, ob + k * 4)[0]
        r = o - BASE
        if r < 0 or r + 4 > lt:
            continue
        ln = struct.unpack_from('<I', plain, r)[0]
        if ln == 0 or ln > 8192 or r + 4 + ln > lt:
            continue
        ok += 1
        if o % 4096 >= 4093:
            txt = plain[r + 4:r + 4 + min(ln, 24)].decode('utf-8', 'replace')
            cross.append((k, o, ln, txt))
    print('valid=%d|cross=%d|cross_ratio=%.4f' % (ok, len(cross), (len(cross) / ok) if ok else 0))
    for k, o, ln, t in cross[:nlist]:
        print('  key=%d off=%d mod=%d len=%d txt=%r' % (k, o, o % 4096, ln, t))
    if len(cross) > nlist:
        print('  ...(%d more)' % (len(cross) - nlist))
    return 0


if __name__ == '__main__':
    sys.exit(main())
