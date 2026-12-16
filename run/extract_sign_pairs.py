# -*- coding: utf-8 -*-
"""只读：从探针日志提取 (path, body, client_sign) 样本。"""
import json
import sys

LOG = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\probe_requests.jsonl"
out = []
with open(LOG, "r", encoding="utf-8", errors="replace") as f:
    for ln in f:
        try:
            r = json.loads(ln)
        except Exception:
            continue
        h = r.get("headers") or {}
        sign = h.get("client_sign") or h.get("Client_Sign") or h.get("Client-Sign")
        if not sign:
            continue
        body = r.get("body_head", "")
        out.append({"t": r.get("t"), "path": r.get("path"), "sign": sign, "body": body, "len": r.get("body_len")})

for r in out[-12:]:
    print(json.dumps(r, ensure_ascii=False))
print("total", len(out))
json.dump(out, open(r"D:\Mau\WorkSpace\azupro\raw\azupro\run\sign_pairs.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
