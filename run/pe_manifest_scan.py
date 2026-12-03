# -*- coding: utf-8 -*-
"""只读 PE manifest 扫描：查找 requestedExecutionLevel 等字符串（ASCII / UTF-16LE）。"""
import sys

PATS = [
    "requestedExecutionLevel",
    "requireAdministrator",
    "highestAvailable",
    "asInvoker",
    "<assembly",
    "trustInfo",
]


def scan(path):
    try:
        with open(path, "rb") as f:
            data = f.read()
    except Exception as e:
        print("== %s ERR %s" % (path, e))
        return
    print("== %s (%d bytes)" % (path, len(data)))
    for pat in PATS:
        pb = pat.encode("ascii")
        hits = []
        start = 0
        while True:
            i = data.find(pb, start)
            if i < 0:
                break
            hits.append(i)
            start = i + 1
            if len(hits) >= 6:
                break
        print("   %-24s ascii hits=%d %s" % (pat, len(hits), hits))
        if hits and pat in ("requestedExecutionLevel", "requireAdministrator", "asInvoker"):
            i = hits[0]
            chunk = data[max(0, i - 160) : i + 320]
            text = chunk.decode("utf-8", "replace")
            safe = text.replace("\r", " ").replace("\n", " ")
            print("      ctx: " + safe.encode("gbk", "replace").decode("gbk"))
    for pat in ("requestedExecutionLevel", "requireAdministrator"):
        p16 = pat.encode("utf-16le")
        i = data.find(p16)
        if i >= 0:
            print("   %-24s utf16le hit=%d" % (pat, i))
    print()


if __name__ == "__main__":
    for p in sys.argv[1:]:
        scan(p)
