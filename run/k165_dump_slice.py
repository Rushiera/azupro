# -*- coding: utf-8 -*-
"""k165_dump_slice.py：按行号区间打印 dump.cs 片段（136 MB / 2.2M 行，逐行读避免整读进内存）。

为什么存在：text-read_lines 对 dump.cs 报 ArgumentOutOfRangeException（行数超工具上限），
而 text-grep 只给 ±10 字符上下文。查类定义（字段 + ProtoMember 注解）需要整段。

用法：
  py-run workspace:azupro/raw/azupro/run/k165_dump_slice.py 2220831 2220900
  py-run workspace:azupro/raw/azupro/run/k165_dump_slice.py 2210671 2210750 --grep ProtoMember
"""
import sys

DUMP = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\il2cppdumper\dump.cs"


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if len(argv) < 3:
        print("usage: k165_dump_slice.py <startLine> <endLine> [--grep <kw>]")
        return 2
    a = int(argv[1])
    b = int(argv[2])
    kw = None
    if "--grep" in argv:
        i = argv.index("--grep")
        if i + 1 < len(argv):
            kw = argv[i + 1]
    n = 0
    with open(DUMP, encoding="utf-8", errors="replace") as f:
        for lineno, line in enumerate(f, 1):
            if lineno > b:
                break
            if lineno < a:
                continue
            if kw and kw not in line:
                continue
            sys.stdout.write("%d:%s" % (lineno, line.rstrip("\n")))
            n += 1
    print("[lines=%d range=%d..%d kw=%s]" % (n, a, b, kw))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
