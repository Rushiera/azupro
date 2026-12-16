# -*- coding: utf-8 -*-
"""用实抓 5001（req_5001_s2.hex）验证 gate 解析链：反解 XOR → 取 clientPub → derive。

用法：py-run parse_real_5001.py
"""
import sys

sys.path.insert(0, r"D:\Mau\WorkSpace\azupro\raw\azupro\run")
import gate_crypto as gc
import gate_server as gs

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

raw = bytes.fromhex(open(r"D:\Mau\WorkSpace\azupro\raw\azupro\run\req_5001_s2.hex", encoding="utf-8").read().strip())
plain = gs.deobfuscate(raw)
print("frame len=%d flag=%d msgId=%d" % (
    int.from_bytes(plain[0:4], "big"), plain[4], int.from_bytes(plain[5:7], "big")))
info = gc.parse_enter_game(bytes(plain[25:]))
print("crypto_version=%r client_pub=%s" % (info["crypto_version"], info["client_public_key"].hex() if info["client_public_key"] else None))
mat = gs.SERVER_HS.derive(info["client_public_key"])
print("material_sha256=%s c2s=%s s2c=%s" % (
    __import__("hashlib").sha256(mat).hexdigest()[:16], mat[0:20].hex()[:16] + "...", mat[20:40].hex()[:16] + "..."))
print("REALPKT_OK")
