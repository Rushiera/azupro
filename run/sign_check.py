# -*- coding: utf-8 -*-
"""只读：检查 Authorization.Sign 的候选算法（MD5 / HMAC）。"""
import hashlib
import hmac
import json


def md5(s):
    if isinstance(s, str):
        s = s.encode("utf-8")
    return hashlib.md5(s).hexdigest().upper()


CASES = [
    {
        "name": "common/config",
        "body": '{"StoreName":"pc"}',
        "sign": "892E446DD42F7217353CD5B8D2184245",
        "time": 1796220612,
    },
    {
        "name": "get-auth",
        "body": '{"Account":"admin@local.com","Code":"123456"}',
        "sign": "9D4FE3D5E7388374408A5BFF71410E0B",
        "time": 1796221809,
    },
    {
        "name": "user/login",
        "body": '{"OpenID":"","Token":"","Type":"yostar","UserName":"","Secret":"","CheckAccount":1}',
        "sign": "85DEDB8F157EF9FECC5E6720C0384504",
        "time": 1796221809,
    },
]

SECRETS = ["abc123456", "local-secret", "local-token", ""]

for c in CASES:
    print("==", c["name"], "sign=", c["sign"])
    body = c["body"]
    t = c["time"]
    cands = {
        "md5(body)": md5(body),
        "md5(body+time)": md5(body + str(t)),
        "md5(time+body)": md5(str(t) + body),
        "md5(time)": md5(str(t)),
    }
    for sec in SECRETS:
        cands["md5(body+%r)" % sec] = md5(body + sec)
        cands["md5(%r+body)" % sec] = md5(sec + body)
        cands["hmac_md5(body,%r)" % sec] = hmac.new(
            sec.encode(), body.encode(), hashlib.md5
        ).hexdigest().upper()
    for k, v in cands.items():
        mark = "  <-- MATCH" if v == c["sign"] else ""
        print("   %-32s %s%s" % (k, v, mark))
