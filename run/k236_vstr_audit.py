"""vstring 池读取越界审计（#167）。

只读：不写容器。输出
  1. 头字段 / vswr 几何 / 文件长度
  2. key 1504838（客户端报错行）的 offset 与 4 B len
  3. 全量 1,631,807 项扫描：非法项（越界 / len==0 / len>8192 / 串尾越界）
  4. 指向「原始备份长度之后」（追加区）的 key 清单与合法性
  5. 追加区字节范围（与原始备份比对的尾部新增区）

用法：py-run k236_vstr_audit.py [--json out]
"""
import json
import os
import struct
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_unappend import BASE, BAK, CUR, SNAP_DIR, VPool  # noqa: E402


def main():
    args = sys.argv[1:]
    target = CUR
    for a in args:
        if a.lower().endswith('.r') and not a.startswith('--'):
            target = a
            break
    cur = VPool(target)
    h = cur.hdr()
    v = cur.vswr()
    obase, sbase, n = cur.geom()
    lt = len(cur.plain)
    bak_size = os.path.getsize(BAK)
    cur_size = os.path.getsize(CUR)
    print('hdr=%r' % (h,))
    print('vswr=%r' % (v,))
    print('geom|obase=%d|sbase=%d|n=%d' % (obase, sbase, n))
    print('plain=%d|file=%d|backup=%d' % (lt, cur_size, bak_size))

    for k in (1504838,):
        off = struct.unpack_from('<I', cur.plain, obase + k * 4)[0]
        rel = off - BASE
        ln = struct.unpack_from('<I', cur.plain, rel)[0] if 0 <= rel + 4 <= lt else -1
        print('probe|key=%d|off=%d|rel=%d|lenfield=%d|tail_left=%d'
              % (k, off, rel, ln, lt - rel))

    bad = []
    append_refs = []
    max_off = 0
    for kk in range(n):
        o = struct.unpack_from('<I', cur.plain, obase + kk * 4)[0]
        if o > max_off:
            max_off = o
        r = o - BASE
        ok = True
        why = ''
        if r < 0 or r + 4 > lt:
            ok = False
            why = 'oor'
        else:
            ln = struct.unpack_from('<I', cur.plain, r)[0]
            if ln == 0 or ln > 8192 or r + 4 + ln > lt:
                ok = False
                why = 'len=%d' % ln
        if not ok:
            bad.append((kk, o, why))
        if o >= bak_size:
            append_refs.append((kk, o, ok, why if not ok else ''))

    print('scan|bad=%d|append_refs=%d|max_off=%d|bak=%d' % (len(bad), len(append_refs), max_off, bak_size))
    for x in bad[:40]:
        print('  BAD key=%d off=%d %s' % x)

    # 追加区：原始备份长度之后的内容里，能被某个 key 合法引用的串数
    tail = lt - (bak_size - BASE)
    print('tail_bytes=%d' % tail)

    from collections import Counter
    print('append_band=%s' % dict(Counter('ok' if a[2] else 'bad' for a in append_refs)))

    if '--json' in args:
        out = args[args.index('--json') + 1]
        with open(out, 'w', encoding='utf-8') as f:
            json.dump({'hdr': h, 'vswr': v, 'geom': [obase, sbase, n],
                       'plain': lt, 'file': cur_size, 'backup': bak_size,
                       'bad': bad, 'append_refs': [list(a[:3]) for a in append_refs]}, f, ensure_ascii=False)
        print('json|%s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
