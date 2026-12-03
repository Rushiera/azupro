"""在 PE / 任意二进制里搜 ASCII 与 UTF-16LE 字符串，输出偏移 + 前后上下文。

用法：python probe_strings.py <dir-or-file> <needle> [max_hits]
判据：命中行给 文件:偏移:上下文；上下文 40 字节内可见 → 判断用途。
"""
import os
import sys


def scan(path, needles, max_hits):
    try:
        with open(path, "rb") as f:
            data = f.read()
    except Exception:
        return []
    low = data.lower()
    out = []
    for needle in needles:
        n = needle.lower()
        nb = n.encode("ascii")
        nb16 = n.encode("utf-16le")
        start = 0
        while len(out) < max_hits:
            i = low.find(nb, start)
            if i < 0:
                break
            start = i + 1
            ctx = data[max(0, i - 24):i + 64]
            try:
                s = ctx.decode("latin1", "replace")
            except Exception:
                s = "?"
            out.append((path, hex(i), "ascii", s.replace("\n", " ").replace("\r", " ")))
        start = 0
        while len(out) < max_hits:
            i = low.find(nb16, start)
            if i < 0:
                break
            start = i + 1
            try:
                s = data[max(0, i - 24):i + 64].decode("utf-16le", "replace")
            except Exception:
                s = "?"
            out.append((path, hex(i), "utf16", s.replace("\n", " ").replace("\r", " ")))
    return out


def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    target = sys.argv[1]
    needles = sys.argv[2].split(",")
    max_hits = int(sys.argv[3]) if len(sys.argv) > 3 else 40
    files = []
    if os.path.isfile(target):
        files = [target]
    else:
        for dp, _, fns in os.walk(target):
            for fn in fns:
                if fn.lower().endswith((".dll", ".exe", ".bin", ".dat", ".assets", ".json", ".bundle", ".node")):
                    files.append(os.path.join(dp, fn))
    n = 0
    for p in files:
        n += 1
        for r in scan(p, needles, max_hits):
            print(f"{r[2]}\t{r[1]}\t{r[0]}\t{r[3]}")
    print(f"scanned={n}")


if __name__ == "__main__":
    main()
