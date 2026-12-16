# -*- coding: utf-8 -*-
"""k185_xor_peek.py —— 解码单份 raw 文件（XOR 0x40）并打印头部与 needle 邻域。

用法：
  py-run workspace:azupro/raw/azupro/run/k185_xor_peek.py <file> [needle] [--head N] [--win W]

判据：头部是否可读 JSON / Lua；needle 命中处上下文可判字段结构。
边界：只读。
"""
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main(argv):
    if not argv:
        print("usage: k185_xor_peek.py <file> [needle] [--head N] [--win W]")
        return 2
    path = argv[0]
    needle = argv[1] if len(argv) > 1 and not argv[1].startswith("--") else None
    head = 1200
    win = 500
    if "--head" in argv:
        head = int(argv[argv.index("--head") + 1])
    if "--win" in argv:
        win = int(argv[argv.index("--win") + 1])
    data = open(path, "rb").read()
    dec = bytes(c ^ 0x40 for c in data)
    print("file=%s size=%d xor=0x40 headLen=%d" % (path, len(data), head))
    print("---- HEAD ----")
    print(dec[:head].decode("utf-8", "replace"))
    if needle:
        nd = needle.encode("utf-8")
        i = dec.find(nd)
        print("---- needle=%r at %d ----" % (needle, i))
        if i >= 0:
            a = max(0, i - win)
            b = min(len(dec), i + win)
            print(dec[a:b].decode("utf-8", "replace"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
