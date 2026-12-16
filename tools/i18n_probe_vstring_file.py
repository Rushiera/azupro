"""把任意 .r 当 vstring/MMap 容器解析（只读）：打印头部 6 个数 + 前若干条字符串。

用法：py-run workspace:azupro/raw/azupro/tools/i18n_probe_vstring_file.py <file1> [file2 ...]
"""
import struct
import sys

sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
import i18n_vstring_patch as P  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def probe(path, sample=8):
    P.LOCAL = path
    try:
        pool = P.Pool()
    except Exception as e:
        print('%s\n  ERR|%s' % (path, e))
        return
    hdr = struct.unpack_from('<6I', pool.plain, 0)
    print('%s\n  content=%d hdr=%s' % (path, len(pool.plain), hdr))
    n = 0
    shown = 0
    for off, ln, b in pool.iter_strings():
        n += 1
        if shown < sample and 3 <= ln <= 60:
            try:
                s = b.decode('utf-8')
            except UnicodeDecodeError:
                continue
            print('    file=%-11d len=%-4d %r' % (off, ln, s[:60]))
            shown += 1
    print('  valid_strings=%d' % n)


def main():
    for p in sys.argv[1:]:
        probe(p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
