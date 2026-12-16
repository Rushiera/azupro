"""bad_utf8 串对照：CUR（新实现）vs BAK（新实现）——判断是「我们写坏」还是「原始如此」（#167）。

对每个在 CUR 新实现下解码失败 / 含 U+FFFD 的 key：
  - 记 CUR 值、BAK 同 key 值、CUR offset 是否在追加区（> bak size）
  - 判定：BAK 好 + CUR 坏 → USER_WROTE（我方损坏）
          BAK 也坏 → NATIVE（原始如此）

用法：py-run k244_vstr_bad_compare.py [--list 60]
"""
import struct
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import BASE, BAK, CUR, VPool  # noqa: E402


def bad_of(v):
    ob, sb, n = v.geom()
    lt = len(v.plain)
    out = []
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
            if '\ufffd' in s:
                out.append((k, o, ln, s))
        except UnicodeDecodeError:
            out.append((k, o, ln, b.decode('utf-8', 'replace')))
    return out


def main():
    args = sys.argv[1:]
    nlist = 60
    if '--list' in args:
        nlist = int(args[args.index('--list') + 1])
    cur = VPool(CUR)
    bak = VPool(BAK)
    bad = bad_of(cur)
    print('cur_bad=%d' % len(bad))
    bak_size = len(bak.plain) + BASE
    stats = {'USER_WROTE': 0, 'NATIVE': 0, 'NO_BAK': 0}
    for k, o, ln, s in bad[:nlist]:
        b = bak.read_key(k)
        badb = (b is None) or ('\ufffd' in (b or ''))
        if b is None:
            tag = 'NO_BAK'
        elif badb:
            tag = 'NATIVE'
        else:
            tag = 'USER_WROTE'
        stats[tag] += 1
        print('key=%-8d off=%-10d in_append=%s len=%-3d tag=%s' % (k, o, o > bak_size, ln, tag))
        print('   CUR=%r' % (s[:40],))
        print('   BAK=%r' % ((b or '')[:40],))
    for k, o, ln, s in bad[nlist:]:
        b = bak.read_key(k)
        badb = (b is None) or ('\ufffd' in (b or ''))
        stats['NO_BAK' if b is None else ('NATIVE' if badb else 'USER_WROTE')] += 1
    print('all=%d|stats=%s' % (len(bad), stats))
    return 0


if __name__ == '__main__':
    sys.exit(main())
