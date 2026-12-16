"""读取 Unity Player.log 尾部并筛关键字（只读，绝对路径在受控根外，只有 python 能到）。

用法：py-run workspace:azupro/raw/azupro/tools/peek_player_log.py [tailN] [关键字1,关键字2]
判据：有输出即读到；无输出 = 日志里没有这些词。
"""
import os
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

CANDS = [
    r'C:\Users\e-hen\AppData\LocalLow\YostarJP\AzurPromiliaJP\Player.log',
    r'C:\Users\e-hen\AppData\LocalLow\Yostar\AzurPromiliaJP\Player.log',
]


def main():
    a = sys.argv[1:]
    tail = int(a[0]) if a else 40
    keys = a[1].split(',') if len(a) > 1 else []
    path = None
    for p in CANDS:
        if os.path.exists(p):
            path = p
            break
    if not path:
        print('NO_PLAYER_LOG|tried=%s' % CANDS)
        return 1
    st = os.stat(path)
    print('log|%s|size=%d|mtime=%s' % (path, st.st_size,
          __import__('time').strftime('%Y-%m-%d %H:%M:%S', __import__('time').localtime(st.st_mtime))))
    lines = open(path, encoding='utf-8', errors='replace').read().splitlines()
    print('lines=%d' % len(lines))
    lo = max(0, len(lines) - tail if not keys else 0)
    if keys:
        for i, ln in enumerate(lines):
            if any(k.lower() in ln.lower() for k in keys):
                print('%6d| %s' % (i + 1, ln[:220]))
    else:
        for i in range(lo, len(lines)):
            print('%6d| %s' % (i + 1, lines[i][:220]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
