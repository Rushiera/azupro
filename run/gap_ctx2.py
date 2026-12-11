"""gap_ctx2.py — 按 needle 文件从 MJLog 抓「错误行 + 前 N 行 + 栈」上下文（一次性分析）。

为什么有 v2：py-run 的 args 传字符串会被空格切开、传 JSON 数组也不解析（实测 2026-12-11），
所以参数面只留「两个不含空格/逗号的路径」，其余全部走文件与默认值。

用法：
  py-run run/gap_ctx2.py <log路径> <needle文件路径>
  （可选第三参 = 每条 needle 最多展示几个命中，默认 2）

输出：<needle文件同目录>/<log主干>_ctx.txt
判据：命中行 = 子串；栈 = 命中行后连续缩进行或含 "  at "（≤12 行）；前 1 行一并带出。
"""

import io
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

BEFORE = 1
STACK_MAX = 12


def main(argv):
    if len(argv) < 3:
        print("usage: gap_ctx2.py <log> <needles_file> [maxhits]")
        return 2
    log = argv[1]
    nf = argv[2]
    maxhits = int(argv[3]) if len(argv) > 3 and argv[3].strip().isdigit() else 2

    if not os.path.isfile(log):
        print("NO_LOG " + log)
        return 2
    if not os.path.isfile(nf):
        print("NO_NEEDLES " + nf)
        return 2

    with open(nf, "r", encoding="utf-8", errors="replace") as f:
        needles = [x.strip() for x in f.read().split("\n") if x.strip()]

    with open(log, "r", encoding="utf-8", errors="replace") as f:
        lines = f.read().split("\n")

    buf = []
    w = buf.append
    w("=== gap_ctx2 · %s ===" % os.path.basename(log))
    w("file_lines=%d needles=%d max=%d" % (len(lines), len(needles), maxhits))
    w("")

    for nd in needles:
        hits = []
        count = 0
        for idx, ln in enumerate(lines):
            if nd in ln:
                count += 1
                if len(hits) < maxhits:
                    hits.append(idx)
        w("--- NEEDLE [%s] total=%d shown=%d" % (nd, count, len(hits)))
        for idx in hits:
            lo = max(0, idx - BEFORE)
            hi = idx
            j = idx + 1
            n = 0
            while j < len(lines) and n < STACK_MAX:
                nxt = lines[j]
                if nxt.startswith("  ") or nxt.startswith("\t") or "  at " in nxt:
                    hi = j
                    n += 1
                    j += 1
                else:
                    break
            for k in range(lo, hi + 1):
                w("%7d | %s" % (k + 1, lines[k]))
            w("")
        w("")

    text = "\n".join(buf)
    stem = os.path.splitext(os.path.basename(log))[0]
    out = os.path.join(os.path.dirname(os.path.abspath(nf)), stem + "_ctx.txt")
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)
    print("out=" + out + " chars=%d" % len(text))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
