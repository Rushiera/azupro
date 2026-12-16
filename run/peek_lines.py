# -*- coding: utf-8 -*-
"""peek_lines.py：按行号区间打印超长文本文件。

为什么需要：`text-read_lines` 对 130 MB 的 dump.cs 跳大行号会报 `ArgumentOutOfRangeException|startLine`，
而 protobuf 字段表都在 22 万行之后。本工具逐行遍历到区间再停，代价约 3–8 s。

用法：py-run workspace:azupro/raw/azupro/run/peek_lines.py <abs_path> <start> <end>
"""
import sys


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if len(argv) < 4:
        print(__doc__)
        return 1
    path, a, b = argv[1], int(argv[2]), int(argv[3])
    n = 0
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f, 1):
            if i < a:
                continue
            if i > b:
                break
            print("%d:%s" % (i, line.rstrip("\n")))
            n += 1
    print("### lines=%d" % n)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
