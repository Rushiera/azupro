"""vstring 越界取证：字节搜索 + 快照差异（#167）。只读。

1) 在指定容器 plain 中搜 b'\\x21\\x00\\x00\\x66'（客户端读到的 len 字节形态）与
   b'\\x66\\x00\\x00\\x21'，给出命中数与偏移
2) 统计「4 字节 = len 但第 4 字节非 0」的串头数量（len<256 的串头通常末 3 字节 0）
3) 两份快照的结构带差异（060809 vs 061205）

用法：py-run k238_vstr_bytes.py
"""
import os
import struct
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import BASE, CUR, SNAP_DIR, VPool, band, diff_ranges  # noqa: E402

FILES = [
    ('cur', None),
    ('060809', os.path.join(SNAP_DIR, 'cur_20261210-060809.r')),
    ('001757', os.path.join(SNAP_DIR, 'cur_20261210_001757.r')),
    ('bak', os.path.join(SNAP_DIR, 'sgxxa7se87k97fk2wumbma.r')),
]

NEEDLES = [b'\x21\x00\x00\x66', b'\x66\x00\x00\x21']


def find_all(buf, needle, cap=10):
    out = []
    i = buf.find(needle)
    while i != -1 and len(out) < cap:
        out.append(i)
        i = buf.find(needle, i + 1)
    return out


def count_all(buf, needle):
    n = 0
    i = buf.find(needle)
    while i != -1:
        n += 1
        i = buf.find(needle, i + 1)
    return n


def main():
    for tag, p in FILES:
        path = CUR if tag == 'cur' else p
        v = VPool(path)
        lt = len(v.plain)
        print('[%s] size=%d plain=%d' % (tag, os.path.getsize(path), lt))
        for nd in NEEDLES:
            hits = find_all(v.plain, nd)
            print('  needle=%s count=%d at=%s' % (nd.hex(), count_all(v.plain, nd), hits[:10]))
        # 串头形态统计：len 字段低 3 字节 == 0（即 4 字节里只有最低字节非零）
        cnt_ok = 0
        cnt_odd = 0
        odd_examples = []
        for off in range(0, lt - 4):
            pass  # 全扫太慢，改为抽样：只对 offset 表引用到的位置统计
        ob, sb, n = v.geom()
        for k in range(0, n, 37):
            o = struct.unpack_from('<I', v.plain, ob + k * 4)[0]
            r = o - BASE
            if 0 <= r + 4 <= lt:
                b = v.plain[r:r + 4]
                if b[1] == 0 and b[2] == 0 and b[3] == 0:
                    cnt_ok += 1
                else:
                    cnt_odd += 1
                    if len(odd_examples) < 5:
                        odd_examples.append((k, o, bytes(b).hex()))
        print('  sample_strheads ok=%d odd=%d examples=%s' % (cnt_ok, cnt_odd, odd_examples))

    # 快照差异
    a = VPool(os.path.join(SNAP_DIR, 'cur_20261210-060809.r'))
    b = VPool(CUR)
    rs = diff_ranges(bytes(a.plain), bytes(b.plain))
    from collections import Counter
    print('[diff 060809 vs cur] ranges=%d bands=%s' % (len(rs), dict(Counter(band(s + BASE) for s, e in rs))))
    for s, e in rs[:25]:
        print('  [%d..%d) len=%d band=%s' % (s + BASE, e + BASE, e - s, band(s + BASE)))
    if len(rs) > 25:
        print('  ... (%d more)' % (len(rs) - 25))
    return 0


if __name__ == '__main__':
    sys.exit(main())
