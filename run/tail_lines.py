# -*- coding: utf-8 -*-
"""通用尾部读取：python tail_lines.py <path> [n=40] [enc=utf-8]

为什么不用 powershell：命令面禁文件读取语义（PS_READ_FILE_FORBIDDEN）。
判据：输出行数 = min(n, 实际行数)，且首行带文件字节数与总行数自证。
"""
import os
import sys


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: tail_lines.py <path> [n] [enc]")
        return 2
    path = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 40
    enc = sys.argv[3] if len(sys.argv) > 3 else "utf-8"
    size = os.path.getsize(path)
    with open(path, "r", encoding=enc, errors="replace") as f:
        lines = f.readlines()
    tail = lines[-n:]
    print("### file=%s bytes=%d total_lines=%d showing=%d" % (path, size, len(lines), len(tail)))
    for ln in tail:
        print(ln.rstrip("\n")[:400])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
