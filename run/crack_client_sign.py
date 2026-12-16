# -*- coding: utf-8 -*-
"""只读：尝试复现 client_sign（body + secret 组合）。"""
import hashlib
import hmac
import json
import urllib.parse

PAIRS = json.load(open(r"D:\Mau\WorkSpace\azupro\raw\azupro\run\sign_pairs.json", encoding="utf-8"))
APP = json.load(open(r"D:\Mau\WorkSpace\azupro\raw\azupro\baseline\appConfig.json", encoding="utf-8"))
# 取 getcdn 与一个 patch 作为双样本
GET = next(p for p in PAIRS if p["path"].endswith("/getcdn"))
PATCH = next(p for p in PAIRS if p["path"].endswith("/patch"))

SECRETS = {
    "apiKey": "3ea4d2aedbb56e7e7d78d2a27faf1174",
    "accountKey": "caf3479552372dbb77369b658c5d1784",
    "payKey": "2b7aa6d28cfdbb4e81733942ea7d5ac6",
    "platformAppSecret": "18a5b14f-174c-449f-b641-6df8e2dd423f",
    "launchSecret": APP["launchSecret"],
    "empty": "",
}

HASHES = {
    "md5": lambda b: hashlib.md5(b).hexdigest(),
    "sha1": lambda b: hashlib.sha1(b).hexdigest(),
    "sha256": lambda b: hashlib.sha256(b).hexdigest(),
}


def variants(pair):
    body = pair["body"]
    path = pair["path"]
    obj = json.loads(body)
    ts = str(obj.get("timestamp", ""))
    compact = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    sorted_compact = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    kv = "&".join("%s=%s" % (k, obj[k]) for k in sorted(obj))
    kv_no_ts = "&".join("%s=%s" % (k, obj[k]) for k in sorted(obj) if k != "timestamp")
    out = {
        "body": body,
        "path": path,
        "path_body": path + body,
        "body_path": body + path,
        "compact": compact,
        "sorted": sorted_compact,
        "kv": kv,
        "kv_no_ts": kv_no_ts,
        "ts": ts,
        "body_ts": body + ts,
        "ts_body": ts + body,
        "url_body": urllib.parse.quote(body, safe=""),
        "lower_body": body.lower(),
        "upper_body": body.upper(),
    }
    return out


def check(fn, label):
    ok = 0
    for pair in (GET, PATCH):
        expect = pair["sign"].lower()
        for vn, data in variants(pair).items():
            if fn(data.encode("utf-8")) == expect:
                ok += 1
                print("HIT", label, vn)
                break
    return ok


for sname, secret in SECRETS.items():
    for hname, hfn in HASHES.items():
        # data + secret / secret + data
        check(lambda b, s=secret, h=hfn: h(b + s.encode()), "%s(data+%s)" % (hname, sname))
        check(lambda b, s=secret, h=hfn: h(s.encode() + b), "%s(%s+data)" % (hname, sname))
        # HMAC
        check(lambda b, s=secret, h=hname: hmac.new(s.encode(), b, getattr(hashlib, h)).hexdigest(), "hmac-%s(%s)" % (hname, sname))
        # md5 then sha256 / sha256 then md5
        check(lambda b, s=secret: hashlib.sha256(hashlib.md5(b + s.encode()).hexdigest().encode()).hexdigest(), "sha256(md5(data+%s))" % sname)
        check(lambda b, s=secret: hashlib.md5(hashlib.sha256(b + s.encode()).hexdigest().encode()).hexdigest(), "md5(sha256(data+%s))" % sname)

# 纯 body 哈希
for hname, hfn in HASHES.items():
    check(lambda b, h=hfn: h(b), "%s(data)" % hname)
