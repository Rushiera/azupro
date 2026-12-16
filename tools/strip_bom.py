# -*- coding: utf-8 -*-
"""去 BOM 工具 — 对给定文件列表剥掉 UTF-8 BOM（幂等；非 BOM 文件跳过）。

用法：
  py-run workspace:azupro/raw/azupro/tools/strip_bom.py <file1> <file2> ...

判据：
  - 输出逐件 `stripped|kept|<path>`；`kept` = 本来就无 BOM
  - 只删前 3 字节 EF BB BF，其余字节不动（长度校验：新 = 旧 - 3）
"""
import os
import sys


def main():
    argv = [a for a in sys.argv[1:] if a]
    if not argv:
        print('usage: strip_bom.py <file> [...] | --dir <目录> [--ext .md]')
        return 1
    paths = []
    if '--dir' in argv:
        root = argv[argv.index('--dir') + 1]
        ext = '.md'
        if '--ext' in argv:
            ext = argv[argv.index('--ext') + 1]
        for base, _dirs, files in os.walk(root):
            for n in files:
                if n.lower().endswith(ext):
                    paths.append(os.path.join(base, n))
        print('walk|root=%s|ext=%s|files=%d' % (root, ext, len(paths)))
    else:
        paths = argv
    for p in paths:
        if not os.path.isfile(p):
            print('missing|%s' % p)
            continue
        with open(p, 'rb') as f:
            data = f.read()
        if data.startswith(b'\xef\xbb\xbf'):
            body = data[3:]
            with open(p, 'wb') as f:
                f.write(body)
            print('stripped|%d->%d|%s' % (len(data), len(body), p))
        else:
            print('kept|%d|%s' % (len(data), p))
    return 0


if __name__ == '__main__':
    sys.exit(main())
