# -*- coding: utf-8 -*-
"""UTF-8 安全的尾部读取：python tail2.py <path> [n=20] [maxlen=300]

与 tail_lines.py 的差别：强制 stdout 用 utf-8 且 errors=replace（GBK 控制台会崩）。
"""
import os
import sys


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    if len(sys.argv) < 2:
        print("usage: tail2.py <path> [n] [maxlen]")
        return 2
    path = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    mx = int(sys.argv[3]) if len(sys.argv) > 3 else 300
    size = os.path.getsize(path)
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
    tail = lines[-n:]
    print("### file=%s bytes=%d total_lines=%d showing=%d" % (path, size, len(lines), len(tail)))
    for ln in tail:
        print(ln.rstrip("\n")[:mx])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
