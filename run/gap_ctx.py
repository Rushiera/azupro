"""gap_ctx.py — 按 needle 从 MJLog 抓「错误行 + 前 N 行 + 栈」上下文（一次性分析）。

用法：
  py-run run/gap_ctx.py <log> <needle1>[,<needle2>...] [--before 2] [--max 3] [--out x.txt]

判据（口径）：
  - 命中行 = 行内包含 needle（子串，大小写敏感）
  - 栈 = 命中行之后连续以空格/制表开头或含 "  at " 的行（最多 12 行）
  - 每条命中只打一次，按 need priority 分组输出

纪律：输出只用 ASCII 标签 + 原文（原文可能是中文），stdout 用 utf-8。
"""

import io
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")


def main(argv):
    if len(argv) < 3:
        print("usage: gap_ctx.py <log> <needles_csv> [--before N] [--max N] [--out path]")
        return 2
    log = argv[1]
    needles = [x.strip() for x in argv[2].split(",") if x.strip()]
    before = 2
    maxhits = 3
    out = None
    i = 3
    while i < len(argv):
        a = argv[i]
        if a == "--before" and i + 1 < len(argv):
            before = int(argv[i + 1]); i += 2
        elif a == "--max" and i + 1 < len(argv):
            maxhits = int(argv[i + 1]); i += 2
        elif a == "--out" and i + 1 < len(argv):
            out = argv[i + 1]; i += 2
        else:
            i += 1

    if not os.path.isfile(log):
        print("NO_LOG " + log)
        return 2

    with open(log, "r", encoding="utf-8", errors="replace") as f:
        lines = f.read().split("\n")

    buf = []
    w = buf.append
    w("=== gap_ctx · %s ===" % os.path.basename(log))
    w("file_lines=%d needles=%d before=%d max=%d" % (len(lines), len(needles), before, maxhits))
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
            lo = max(0, idx - before)
            # 栈：命中行之后连续缩进行 / "  at "
            hi = idx
            stack_lines = 0
            j = idx + 1
            while j < len(lines) and stack_lines < 12:
                nxt = lines[j]
                if nxt.startswith("  ") or nxt.startswith("\t") or "  at " in nxt:
                    hi = j
                    stack_lines += 1
                    j += 1
                else:
                    break
            for k in range(lo, hi + 1):
                w("%7d | %s" % (k + 1, lines[k]))
            w("")
        w("")

    text = "\n".join(buf)
    if out:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
        print("out=" + out + " chars=%d" % len(text))
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
