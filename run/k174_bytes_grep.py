# -*- coding: utf-8 -*-
"""k174_bytes_grep.py —— 任意文件里的字节/文本检索（带偏移，二进制安全）。

为什么单独一个：k127_strdump 的根是 StreamingAssets/.res 且只 dump 串；
查 manifest / 清单 / 缓存文件时需要「按 needle 在任意文件里定位」。

用法：
  py-run workspace:azupro/raw/azupro/run/k174_bytes_grep.py <文件路径> <needle1,needle2,...> [--ctx 64]
  py-run workspace:azupro/raw/azupro/run/k174_bytes_grep.py <文件路径> --hex 4c524742   # 十六进制 needle
  py-run workspace:azupro/raw/azupro/run/k174_bytes_grep.py <文件路径> --strs 8         # 列 >=8 的可打印串（前 60 条）

判据：命中输出 offset + 上下文 ascii/hex；无命中明确打 NOT_FOUND（不是错误）。
边界：只读，不写盘。
"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main(argv):
    if len(argv) < 2:
        print("usage: k174_bytes_grep.py <file> <needle1,needle2|--hex H|--strs N> [--ctx N]")
        return 2
    path = argv[0] if not argv[0][1:2] == ":" else argv[0]
    # 允许 Workspace: 之类的前缀（调用方一般给绝对路径）
    path = path.replace("workspace:", r"D:\Mau\WorkSpace")
    data = open(path, "rb").read()
    ctx = 48
    if "--ctx" in argv:
        ctx = int(argv[argv.index("--ctx") + 1])

    if "--strs" in argv:
        n = int(argv[argv.index("--strs") + 1])
        runs = [(m.start(), m.group()) for m in re.finditer(rb"[\x20-\x7e]{%d,}" % n, data)]
        print("file=%s size=%d runs(>=%d)=%d" % (os.path.basename(path), len(data), n, len(runs)))
        for at, s in runs[:60]:
            print("  @%-10d %r" % (at, s[:120]))
        return 0

    needles = []
    if "--hex" in argv:
        h = argv[argv.index("--hex") + 1].replace(" ", "")
        needles = [bytes.fromhex(h)]
    else:
        needles = [s.encode("utf-8") for s in argv[1].split(",") if s]

    total = 0
    for nd in needles:
        hits = []
        p = 0
        while True:
            i = data.find(nd, p)
            if i < 0:
                break
            hits.append(i)
            p = i + 1
            if len(hits) >= 20:
                break
        print("needle=%r hits=%d" % (nd, len(hits)))
        total += len(hits)
        for i in hits[:20]:
            a = max(0, i - ctx)
            b = min(len(data), i + len(nd) + ctx)
            seg = data[a:b]
            asc = "".join(chr(c) if 32 <= c < 127 else "." for c in seg)
            print("  @%-10d ascii=%s" % (i, asc))
            print("  %-11s hex=%s" % ("", seg.hex(" ")))
    if total == 0:
        print("NOT_FOUND（0 命中，不是错误）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
