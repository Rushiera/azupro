"""log_tail.py — 取日志尾部 N 行里含 needle 的「最后若干条」+ 前 1 行上下文。

用法：py-run run/log_tail.py <log> [tail_n=200] [needle=空] [maxhits=0=全部]
输出：<log 同目录>/tail.txt；stdout 只回一行摘要（total / tail / hits / shown）。
为什么：powershell 的 Get-Content 被禁（文件读取只能走 text-*），而 60+ MB 日志按行号定位不便。
"""
import io
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")


def main(argv):
    if len(argv) < 2:
        print("usage: log_tail.py <log> [tail_n] [needle] [maxhits]")
        return 2
    log = argv[1]
    n = int(argv[2]) if len(argv) > 2 and argv[2].isdigit() else 200
    needle = argv[3] if len(argv) > 3 else ""
    maxhits = int(argv[4]) if len(argv) > 4 and argv[4].isdigit() else 0
    out = os.path.join(os.path.dirname(os.path.abspath(log)), "tail.txt")

    if not os.path.isfile(log):
        print("NO_LOG " + log)
        return 2
    with open(log, "r", encoding="utf-8", errors="replace") as f:
        lines = f.read().split("\n")
    base = max(0, len(lines) - n)
    tail = lines[base:]
    hits = [i for i, s in enumerate(tail) if (not needle or needle in s)]
    shown = hits[-maxhits:] if (maxhits and len(hits) > maxhits) else hits

    body = []
    for i in shown:
        lineno = base + i + 1
        if i > 0:
            body.append("%7d | %s" % (lineno - 1, tail[i - 1][:400]))
        body.append("%7d | %s" % (lineno, tail[i][:400]))
        # 追栈：最多 10 行缩进行
        j, cnt = i + 1, 0
        while j < len(tail) and cnt < 10:
            nxt = tail[j]
            if nxt.startswith("  ") or nxt.startswith("\t") or "  at " in nxt:
                body.append("%7d | %s" % (base + j + 1, nxt[:400]))
                cnt += 1
                j += 1
            else:
                break
        body.append("")

    text = "total_lines=%d tail=%d needle=%r hits=%d shown=%d\n%s\n" % (
        len(lines), len(tail), needle, len(hits), len(shown), "\n".join(body))
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)
    print("out=%s total=%d tail=%d hits=%d shown=%d" % (out, len(lines), len(tail), len(hits), len(shown)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
