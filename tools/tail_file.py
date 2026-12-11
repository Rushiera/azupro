# -*- coding: utf-8 -*-
"""tail_file —— 读任意文本文件的末 N 行（大日志用；不整读进内存）。

用法：py-run tools/tail_file.py <path> [n] [needle]
  n       末 N 行（默认 40）
  needle  可选：只打印含该子串的行（仍取末 N 行范围内）
"""
import io
import sys


def main(argv):
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    path = argv[1]
    n = int(argv[2]) if len(argv) > 2 else 40
    needle = argv[3] if len(argv) > 3 else None
    with io.open(path, 'rb') as f:
        f.seek(0, 2)
        size = f.tell()
        step = min(size, 400000)
        f.seek(size - step)
        data = f.read()
    lines = data.decode('utf-8', 'replace').splitlines()
    if needle:
        lines = [l for l in lines if needle in l]
    for l in lines[-n:]:
        print(l)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
