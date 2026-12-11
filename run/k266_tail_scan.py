# -*- coding: utf-8 -*-
"""k266 —— 通用「文件尾部按标记抓行」（只读；powershell 禁管道，Select-String 用不了）。

用法：py-run k266_tail_scan.py <文件> <标记> [尾字节数=4000000] [最多行=40]
判据：`SIZE=` 给文件大小与扫描起点；`HITS=` 给命中数；随后逐行（截 600 字符）。
"""
import os
import sys


def main():
    if len(sys.argv) < 3:
        print('ERR|usage: k266_tail_scan.py <file> <marker> [tail_bytes] [max_lines]')
        return 2
    path = sys.argv[1]
    marker = sys.argv[2]
    tail = int(sys.argv[3]) if len(sys.argv) > 3 else 4 * 1024 * 1024
    keep = int(sys.argv[4]) if len(sys.argv) > 4 else 40
    if not os.path.exists(path):
        print('ERR|no_file|%s' % path)
        return 1
    size = os.path.getsize(path)
    start = max(0, size - tail)
    with open(path, 'rb') as f:
        f.seek(start)
        blob = f.read()
    text = blob.decode('utf-8', 'replace')
    lines = [ln for ln in text.splitlines() if marker in ln]
    print('FILE|%s|size=%d|from=%d' % (os.path.basename(path), size, start))
    print('HITS=%d' % len(lines))
    for ln in lines[-keep:]:
        print(ln[:600])
    return 0


if __name__ == '__main__':
    sys.exit(main())
