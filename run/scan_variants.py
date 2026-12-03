# -*- coding: utf-8 -*-
"""只读：按变体词表扫描文件（ASCII / UTF-16LE）。"""
import sys

TERMS = [
    "OpenID",
    "OpenId",
    "Openid",
    "openid",
    "open_id",
    "CheckAccount",
    "checkAccount",
    "Checkaccount",
    "UserName",
    "Username",
    "username",
    "user_name",
    "Secret",
    "secret",
    "Token",
    "token",
    "YostarUser",
    "AuthResult",
    "LoginResult",
    "R_MSG",
    "R_DATA",
    "R_CODE",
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
        hits = []
        start = 0
        pb = term.encode("ascii", "ignore")
        while True:
            i = data.find(pb, start)
            if i < 0:
                break
            hits.append(i)
            start = i + 1
            if len(hits) >= 4:
                break
        if hits:
            print("   %-18s hits=%d %s" % (term, len(hits), hits))
    print()


if __name__ == "__main__":
    for p in sys.argv[1:]:
        scan(p, TERMS)
