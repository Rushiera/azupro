"""批量探测目录内 .r 是不是 MMap/vstring 容器（只读）。

对每个 .r：按 [8 B 前缀][4112 B AES-CBC][@4120 XOR] 解出 content 头 24 B，
打印 totalBytes/startPosition/offsetStartPosition/hashStartPosition/bucketsCount/stringsCount，
并标出「像 vstring」的（buckets 1e6 量级 或 strings 1e6 量级）。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_probe_container.py <目录>
"""
import os
import struct
import sys

from Crypto.Cipher import AES

KEY = bytes.fromhex('c622794f63860f3c6e18132e2f08892aff235ae89110595c1f1e3092c81cf297')
IV = bytes.fromhex('9774562a1898c9f71b4a3a0af29edfeb')
BASE = 4120

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def main():
    d = sys.argv[1]
    files = []
    with os.scandir(d) as it:
        for e in it:
            if e.is_file() and e.name.endswith('.r'):
                files.append((e.stat().st_size, e.path, e.name))
    files.sort()
    print('dir=%s files=%d' % (d, len(files)))
    for size, p, name in files:
        try:
            with open(p, 'rb') as f:
                head = f.read(BASE + 64)
        except Exception as e:
            print('ERR %s %s' % (name, e))
            continue
        try:
            pt = AES.new(KEY, AES.MODE_CBC, IV).decrypt(head[8:8 + 4112])
        except Exception:
            print('%-30s size=%-12d AES_FAIL' % (name, size))
            continue
        v = struct.unpack_from('<6I', pt, 0)
        mark = ''
        if 500000 <= v[4] <= 5000000 or 500000 <= v[5] <= 5000000:
            mark = '  <== vstring-ish'
        print('%-30s size=%-12d hdr=%s%s' % (name, size, v, mark))
    return 0


if __name__ == '__main__':
    sys.exit(main())
