"""校验 _sym 修复：旧实现 vs 新实现的 plain 差异是否全落在 mod 4096 ∈ [0,23]（#167）。

同时用新 plain 全量扫描串内容：UTF-8 替换字符 / 非法解码的条数与前 N 例。

用法：py-run k243_verify_sym.py [--file <r>] [--list 30]
"""
import struct
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import BASE, CUR, VPool  # noqa: E402

BLK = 4096
BATCH = 16 << 20


def old_sym(v, blob, base_off):
    """旧实现（2026-12-10 前）：固定步长 4096 从 base_off 起，跨块复用上一块掩码。"""
    n = len(blob)
    out = bytearray(n)
    for off in range(0, n, BATCH):
        take = min(BATCH, n - off)
        q0 = base_off + off
        seg = blob[off:off + take]
        m = bytearray(take)
        for bo in range(0, take, BLK):
            lnb = min(BLK, take - bo)
            mm = v._mask(q0 + bo)[:lnb]
            m[bo:bo + lnb] = mm
        out[off:off + take] = (int.from_bytes(seg, 'little')
                               ^ int.from_bytes(bytes(m), 'little')).to_bytes(take, 'little')
    return bytes(out)


def main():
    args = sys.argv[1:]
    path = CUR
    nlist = 30
    for a in args:
        if a.lower().endswith('.r') and not a.startswith('--'):
            path = a
    if '--list' in args:
        nlist = int(args[args.index('--list') + 1])

    v = VPool(path)
    newp = bytes(v.plain)
    with open(path, 'rb') as f:
        head = f.read(BASE + 4096)
        rest = f.read()
    raw = (head[BASE:] + rest)
    v._cache = {}
    oldp = old_sym(v, raw, BASE)
    print('size=%d plain=%d' % (len(raw), len(newp)))
    diffs = []
    for i in range(min(len(oldp), len(newp))):
        if oldp[i] != newp[i]:
            diffs.append(i)
    print('diff_bytes=%d' % len(diffs))
    from collections import Counter
    cnt = Counter((i + BASE) % 4096 for i in diffs)
    inband = sum(c for r, c in cnt.items() if r <= 23)
    outband = len(diffs) - inband
    print('diff_band|in_0_23=%d|out=%d|examples=%s' % (inband, outband, sorted(cnt)[:5]))
    if outband:
        bad = [i for i in diffs if (i + BASE) % 4096 > 23][:10]
        print('  OUTBAND sample=%s' % [(i + BASE) for i in bad])

    # 新 plain 全量串体检
    ob, sb, n = v.geom()
    lt = len(v.plain)
    bad_utf8 = []
    for k in range(n):
        o = struct.unpack_from('<I', v.plain, ob + k * 4)[0]
        r = o - BASE
        if r < 0 or r + 4 > lt:
            continue
        ln = struct.unpack_from('<I', v.plain, r)[0]
        if ln == 0 or ln > 8192 or r + 4 + ln > lt:
            continue
        b = bytes(v.plain[r + 4:r + 4 + ln])
        try:
            s = b.decode('utf-8')
        except UnicodeDecodeError:
            bad_utf8.append((k, o, ln, b[:24].hex()))
            continue
        if '\ufffd' in s:
            bad_utf8.append((k, o, ln, b[:24].hex()))
    print('bad_utf8=%d' % len(bad_utf8))
    for k, o, ln, h in bad_utf8[:nlist]:
        print('  key=%-8d off=%-10d mod=%4d len=%-3d head=%s' % (k, o, o % 4096, ln, h))
    if len(bad_utf8) > nlist:
        print('  ...(%d more)' % (len(bad_utf8) - nlist))
    return 0


if __name__ == '__main__':
    sys.exit(main())
