# -*- coding: utf-8 -*-
"""只读：过滤 probe_requests.jsonl 中指定时间之后的指定路径，打印 body。"""
import json
import sys

path = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\probe_requests.jsonl"
since = sys.argv[1] if len(sys.argv) > 1 else "2026-12-02T22:41"
wanted = set(sys.argv[2:]) if len(sys.argv) > 2 else {
    "/jp-sdk-api-/yostar/get-auth",
    "/jp-sdk-api-/user/login",
    "/jp-sdk-api-/user/detail",
}

with open(path, "r", encoding="utf-8") as f:
    for line in f:
        try:
            rec = json.loads(line)
        except Exception:
            continue
        if rec.get("t", "") < since:
            continue
        if rec.get("path") not in wanted:
            continue
        print("== %s %s body_len=%s" % (rec.get("t"), rec.get("path"), rec.get("body_len")))
        print("   body: %s" % rec.get("body_head"))
        auth = rec.get("headers", {}).get("Authorization")
        if auth:
            print("   auth: %s" % auth)
