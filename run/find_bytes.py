# -*- coding: utf-8 -*-
"""只读：在文件里搜子串（ASCII + UTF-16LE），输出偏移与上下文。
用法：python find_bytes.py <file> <子串> [<子串> ...]
"""
import sys


def safe(b):
    if isinstance(b, str):
        return b.encode("ascii", "replace").decode("ascii")
    return b.decode("latin-1", "replace").replace("\x00", ".").encode("ascii", "replace").decode("ascii")


def main():
    path = sys.argv[1]
    pats = sys.argv[2:]
    data = open(path, "rb").read()
    print("== %s (%d B)" % (path, len(data)))
    for p in pats:
        for label, enc in (("a", p.encode("utf-8")), ("w", p.encode("utf-16le"))):
            cnt = data.count(enc)
            if not cnt:
                continue
            i = data.find(enc)
            ctx = safe(data[max(0, i - 64):i + 128])
            print("[%s] %-24s x%-5d off=%#x  %s" % (label, safe(p), cnt, i, safe(data[max(0, i - 64):i + 128])[:160]))


if __name__ == "__main__":
    main()
