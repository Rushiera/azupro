"""两个 vstring 容器按「offset 表 key」对齐抽样（只读）。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_align_test.py <A.r> <B.r> [--from 1505000] [--count 20]
打印每个 key 在 A / B 里解析出的字符串，用来判断两版是否同 key 同义。
"""
import struct
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
import i18n_vstring_patch as P  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def load(path):
    P.LOCAL = path
    return P.Pool()


def at(pool, key):
    base = P.OFF_TABLE_FILE - P.BASE
    plain = pool.plain
    n = len(plain)
    p = base + key * 4
    if p + 4 > n:
        return None
    off = struct.unpack_from('<I', plain, p)[0]
    rel = off - P.BASE
    if rel < 0 or rel + 4 >= n:
        return None
    ln = struct.unpack_from('<I', plain, rel)[0]
    if ln == 0 or ln > 20000 or rel + 4 + ln > n:
        return None
    try:
        return plain[rel + 4:rel + 4 + ln].decode('utf-8')
    except UnicodeDecodeError:
        return None


def main():
    a_path, b_path = sys.argv[1], sys.argv[2]
    k0 = 1505000
    cnt = 20
    if '--from' in sys.argv:
        k0 = int(sys.argv[sys.argv.index('--from') + 1])
    if '--count' in sys.argv:
        cnt = int(sys.argv[sys.argv.index('--count') + 1])
    A = load(a_path)
    B = load(b_path)
    print('A=%s content=%d' % (a_path, len(A.plain)))
    print('B=%s content=%d' % (b_path, len(B.plain)))
    hit = 0
    for k in range(k0, k0 + cnt):
        sa, sb = at(A, k), at(B, k)
        if sa and sb:
            hit += 1
        print('  key=%-8d A=%-34r B=%r' % (k, (sa or '')[:34], (sb or '')[:34]))
    print('both=%d/%d' % (hit, cnt))
    return 0


if __name__ == '__main__':
    sys.exit(main())
