# -*- coding: utf-8 -*-
"""只读：按给定词表扫描文件中的 ASCII / UTF-16LE 命中。"""
import sys

TERMS = [
    "CheckAccount",
    "OpenID",
    "UserName",
    "Secret",
    "get-auth",
    "send-code",
    "yostar",
    "R_CODE",
    "ResultCode",
    "ErrorCode",
    "Assembly-CSharp",
    "MJUnionSDK",
    "JapanPcStrategy",
    "TriggerBeginLogin",
]


def scan(path, terms):
    try:
        with open(path, "rb") as f:
            data = f.read()
    except Exception as e:
        print("== %s ERR %s" % (path, e))
        return
    print("== %s (%d bytes)" % (path, len(data)))
    for term in terms:
        for enc, label in ((term.encode("ascii", "ignore"), "a"), (term.encode("utf-16le"), "w")):
            hits = []
            start = 0
            while True:
                i = data.find(enc, start)
                if i < 0:
                    break
                hits.append(i)
                start = i + 1
                if len(hits) >= 4:
                    break
            if hits:
                print("   %-20s %s hits=%d %s" % (term, label, len(hits), hits))
    print()


if __name__ == "__main__":
    paths = sys.argv[1:]
    for p in paths:
        scan(p, TERMS)
