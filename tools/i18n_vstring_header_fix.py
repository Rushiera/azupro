"""vstring 头 totalBytes 校准（追加式写回后必须让映射覆盖整段）。

规则（由两次实测反推，稳定成立）：
    totalBytes + startPosition(30,451,648) + 4,096 == 文件字节数
字段位置：content 偏移 30,451,624（= 文件 30,455,744）。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_vstring_header_fix.py [--apply]
"""
import os
import struct
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
from i18n_vstring_patch import Pool, BASE, LOCAL  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

FIELD_FILE = 30_455_744
START_POSITION = 30_451_648
SLACK = 4_096


def main():
    size = os.path.getsize(LOCAL)
    want = size - START_POSITION - SLACK
    pool = Pool()
    rel = FIELD_FILE - BASE
    cur = struct.unpack_from('<I', pool.plain, rel)[0]
    print('file_len=%d cur_totalBytes=%d want=%d delta=%d' % (size, cur, want, want - cur))
    if cur == want:
        print('OK|no_change')
        return 0
    if '--apply' not in sys.argv:
        print('DRY-RUN|no_write')
        return 0
    struct.pack_into('<I', pool.plain, rel, want)
    pool.write_back()
    fresh = Pool()
    got = struct.unpack_from('<I', fresh.plain, rel)[0]
    print('header|%d|ok=%s' % (got, got == want))
    return 0 if got == want else 1


if __name__ == '__main__':
    sys.exit(main())
