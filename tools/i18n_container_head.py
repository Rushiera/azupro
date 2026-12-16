"""打印任意 .r 的容器头（只解密前 64 KB，秒级）。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_container_head.py <file1> [file2 ...]
输出：size / content 前 6 个 u32 / 前 64 B 十六进制 + ASCII / 可打印率
"""
import os
import struct
import sys

from Crypto.Cipher import AES

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

KEY = bytes.fromhex('c622794f63860f3c6e18132e2f08892aff235ae89110595c1f1e3092c81cf297')
IV = bytes.fromhex('9774562a1898c9f71b4a3a0af29edfeb')
BASE = 4120
BLK = 4096


def load_keys(path):
    with open(path, 'rb') as f:
        head = f.read(BASE + 64)
    pt = AES.new(KEY, AES.MODE_CBC, IV).decrypt(head[8:8 + 4112])
    return pt[:4096]


def decrypt_head(path, n=65536):
    keys = load_keys(path)
    with open(path, 'rb') as f:
        f.seek(BASE)
        blob = f.read(n)
    out = bytearray(len(blob))
    for bo in range(0, len(blob), BLK):
        ln = min(BLK, len(blob) - bo)
        q0 = BASE + bo
        k1 = keys[(q0 >> 12) & 0xFF]
        s = (q0 + k1) & 0xFFF
        m = keys[s:] + keys[:s]
        seg = blob[bo:bo + ln]
        val = int.from_bytes(seg, 'little') ^ int.from_bytes(m[:ln], 'little')
        out[bo:bo + ln] = val.to_bytes(ln, 'little')
    return keys, bytes(out)


def main():
    for path in sys.argv[1:]:
        try:
            keys, plain = decrypt_head(path)
        except Exception as e:
            print('%s\n  ERR|%s' % (path, e))
            continue
        hdr = struct.unpack_from('<6I', plain, 0)
        printable = sum(1 for c in plain[:65536] if 32 <= c < 127 or c >= 0xE0)
        print('%s\n  size=%d hdr=%s printable=%.2f' % (path, os.path.getsize(path), hdr, printable / 65536.0))
        print('  hex  : %s' % plain[:64].hex(' '))
        print('  ascii: %s' % ''.join(chr(c) if 32 <= c < 127 else '.' for c in plain[:64]))
        print('  keys0: %s' % keys[:16].hex(' '))
    return 0


if __name__ == '__main__':
    sys.exit(main())
