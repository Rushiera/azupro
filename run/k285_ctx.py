"""k285_ctx.py — 按字节偏移读超大文本文件的上下文（dump.cs 这类单行超长文件用）。

用法：py-run workspace:azupro/raw/azupro/run/k285_ctx.py <file> <offset> [span]
判据：stdout 打印该偏移前后 span 字节（默认 3000）；仅用于定位符号，不解析。
"""
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")


def main(argv):
    if len(argv) < 3:
        print("usage: k285_ctx.py <file> <offset> [span]")
        return 2
    path, off = argv[1], int(argv[2])
    span = int(argv[3]) if len(argv) > 3 else 3000
    with open(path, "rb") as f:
        f.seek(max(0, off - span // 2))
        data = f.read(span)
    print(data.decode("utf-8", "replace"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
