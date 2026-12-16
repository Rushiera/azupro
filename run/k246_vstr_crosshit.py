"""精确检出「内容跨 [0,23] 区」的串（旧 _sym 写坏全集，#167）。

判据：某串字节区间 [off+4, off+4+len) 与任一「4 KB 块头 24 字节窗口」
      4096k..4096k+24（文件绝对偏移）相交 → 该串被旧实现写坏过
      （坏可能仍是合法 UTF-8，故不能只靠 decode 失败检测）。

同时给出新读（客户端真实值）与旧读（旧工具视图）的文本对比。

用法：py-run k246_vstr_crosshit.py [--list 80]
"""
import struct
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import BASE, CUR, VPool  # noqa: E402


def main():
    args = sys.argv[1:]
    nlist = 80
    if '--list' in args:
        nlist = int(args[args.index('--list') + 1])
    v = VPool(CUR)
    newp = bytes(v.plain)
    # 旧实现 plain
    with open(CUR, 'rb') as f:
        head = f.read(BASE + 4096)
        rest = f.read()
    raw = head[BASE:] + rest
    n = len(raw)
    oldp = bytearray(n)
    BATCH = 16 << 20
    BLK = 4096
    v._cache = {}
    for off in range(0, n, BATCH):
        take = min(BATCH, n - off)
        q0 = BASE + off
        seg = raw[off:off + take]
        m = bytearray(take)
        for bo in range(0, take, BLK):
            lnb = min(BLK, take - bo)
            m[bo:bo + lnb] = v._mask(q0 + bo)[:lnb]
        oldp[off:off + take] = (int.from_bytes(seg, 'little')
                                ^ int.from_bytes(bytes(m), 'little')).to_bytes(take, 'little')
    oldp = bytes(oldp)

    ob, sb, cnt = v.geom()
    lt = len(newp)
    import os as _os
    bak_size = _os.path.getsize(_os.path.join(
        r'D:\Mau\WorkSpace\azupro\raw\azupro\vendor-backup\vstring_pool', 'sgxxa7se87k97fk2wumbma.r'))
    hits = []
    for k in range(cnt):
        o = struct.unpack_from('<I', newp, ob + k * 4)[0]
        if o <= bak_size:
            continue  # 原始区：未被我方写过，文件字节本来就正确（旧视图乱码是假象）
        r = o - BASE
        if r < 0 or r + 4 > lt:
            continue
        ln = struct.unpack_from('<I', newp, r)[0]
        if ln == 0 or ln > 8192 or r + 4 + ln > lt:
            continue
        s_file = r + BASE              # len 字段起点（4 B）
        e_file = s_file + 4 + ln       # 串尾（含文本）
        if (s_file // 4096) == ((e_file - 1) // 4096):
            continue                   # 不跨 4 KB 块 → 逐条写入时整段同块，不会用错掩码
        nb = newp[r + 4:r + 4 + ln]
        ob2 = oldp[r + 4:r + 4 + ln]
        if nb == ob2:
            continue
        hits.append((k, o, ln, nb.decode('utf-8', 'replace'), ob2.decode('utf-8', 'replace')))

    print('cross_hit=%d' % len(hits))
    for k, o, ln, newt, oldt in hits[:nlist]:
        print('key=%-8d off=%-10d mod=%4d len=%-3d' % (k, o, o % 4096, ln))
        print('   NEW=%r' % (newt[:44],))
        print('   OLD=%r' % (oldt[:44],))
    if len(hits) > nlist:
        print('  ...(%d more)' % (len(hits) - nlist))
    return 0


if __name__ == '__main__':
    sys.exit(main())
