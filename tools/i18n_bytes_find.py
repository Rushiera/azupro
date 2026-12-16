"""在文件里按字节找 needle（可选先解密：--decrypt 视为 vstring 家族容器）。

用法：
  py-run workspace:azupro/raw/azupro/tools/i18n_bytes_find.py <file> <needle1> [needle2 ...] [--decrypt] [--limit 6]
"""
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def main():
    args = sys.argv[1:]
    decrypt = '--decrypt' in args
    limit = 6
    if '--limit' in args:
        limit = int(args[args.index('--limit') + 1])
    plain_args = [a for a in args if a not in ('--decrypt',) and not a.startswith('--limit') and a != str(limit)]
    path = plain_args[0]
    needles = [a.encode('utf-8') for a in plain_args[1:]]
    if decrypt:
        sys.path.insert(0, r'D:\Mau\WorkSpace\azupro\raw\azupro\tools')
        from i18n_vstring_unappend import VPool  # noqa: E402
        data = bytes(VPool(path).plain)
        base = 4120
    else:
        with open(path, 'rb') as f:
            data = f.read()
        base = 0
    print('file=%s size=%d decrypt=%s' % (path, len(data), decrypt))
    for nb in needles:
        pos = []
        start = 0
        while len(pos) < limit:
            i = data.find(nb, start)
            if i < 0:
                break
            pos.append(i)
            start = i + 1
        print('needle=%r hits>=%d' % (nb.decode('utf-8', 'replace'), len(pos)))
        for p in pos:
            ctx = data[max(0, p - 32):p + len(nb) + 32]
            try:
                s = ctx.decode('utf-8', 'replace')
            except Exception:
                s = repr(ctx)
            print('  @%d (file %d) %r' % (p, p + base, s))
    return 0


if __name__ == '__main__':
    sys.exit(main())
