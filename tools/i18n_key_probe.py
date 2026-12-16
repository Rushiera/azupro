"""探测「表 string 列的值 → 池内字符串」的正确解释（只读）。

对指定表的第 N 行，取每列 string 值 v，尝试多种解释并打印解出的串：
  A) 池 offset 表：off = u32(池文件 30,451,668 + v*4) -> [u32 len][utf8] @ off
  B) 直接把 v 当文件偏移
  C) v + 4120
  D) v + 表记录偏移
用法：py-run workspace:azupro/raw/azupro/tools/i18n_key_probe.py <表名> [--row N]
"""
import struct
import sys

RUN = r'D:\Mau\WorkSpace\azupro\raw\azupro\run'
TOOLS = r'D:\Mau\WorkSpace\azupro\raw\azupro\tools'
sys.path.insert(0, RUN)
sys.path.insert(0, TOOLS)

import k166_read_table as K  # noqa: E402
from i18n_vstring_patch import Pool, BASE, OFF_TABLE_FILE  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else 'common_item'
    row = 0
    if '--row' in sys.argv:
        row = int(sys.argv[sys.argv.index('--row') + 1])
    dec, entries = K.load()
    t = K.Table(dec, entries[name], name)
    pool = Pool()
    plain = pool.plain
    tbl = OFF_TABLE_FILE - BASE
    n = len(plain)

    def at_file_off(off):
        rel = off - BASE
        if rel < 0 or rel + 4 >= n:
            return None
        ln = int.from_bytes(plain[rel:rel + 4], 'little')
        if 0 < ln < 20000 and rel + 4 + ln <= n:
            try:
                return plain[rel + 4:rel + 4 + ln].decode('utf-8')
            except UnicodeDecodeError:
                return None
        return None

    def via_key(k):
        p = tbl + k * 4
        if p + 4 > n:
            return None, None
        off = int.from_bytes(plain[p:p + 4], 'little')
        return off, at_file_off(off)

    vals = t.raw_row(row)
    print('table=%s row=%d id=%s cols=%d' % (name, row, t.keys()[row], t.cols))
    for c, v in enumerate(vals):
        ty = t.types[c] if c < len(t.types) else '?'
        col = t.names[c] if c < len(t.names) else '?'
        if ty != 'string':
            continue
        off, sa = via_key(v)
        sb = at_file_off(v)
        sc = at_file_off(v + BASE)
        sd = at_file_off(v + t.off)
        print('  %-16s v=%-10d A(off=%s)=%r  B=%r  C=%r  D=%r'
              % (col, v, off, (sa or '')[:40], (sb or '')[:40], (sc or '')[:40], (sd or '')[:40]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
