# -*- coding: utf-8 -*-
"""对 raw_base 的两个高熵文件做解码试探：XOR / AES(本作 key) / UnityCN 变换 / 压缩格式。

用法：py-run k130_rawbase_try.py <文件名> [包名]
"""
import os
import sys
import zlib

import UnityPy.helpers.ArchiveStorageManager as ASM

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
name = sys.argv[1]
pkg = sys.argv[2] if len(sys.argv) > 2 else "raw_base_package"
data = open(os.path.join(BASE, pkg, name), "rb").read()
print("file=%s size=%d head=%s" % (name, len(data), data[:16].hex(" ")), flush=True)


def pr(b):
    return 0.0 if not b else sum(1 for c in b[:1024] if 9 <= c <= 13 or 32 <= c < 127) / min(1024, len(b))


print("printable_ratio(raw)=%.3f" % pr(data), flush=True)

print("\nASM public names:", [n for n in dir(ASM) if not n.startswith("_")][:40], flush=True)

# 1) 单字节 XOR
best = sorted(((pr(bytes(c ^ k for c in data[:2048])), k) for k in range(1, 256)), reverse=True)[:3]
print("\nxor best:", [(k, round(r, 2)) for r, k in best], flush=True)

# 2) AES 试钥匙（ECB/CTR）
try:
    from Crypto.Cipher import AES
    key = b"z4l23bh5#35h&321"
    for tag, fn in (("ECB", lambda: AES.new(key, AES.MODE_ECB).decrypt(data[:16 * 64])),
                    ("CTR", lambda: AES.new(key, AES.MODE_CTR, nonce=b"").decrypt(data[:4096]))):
        try:
            d = fn()
            print("AES-%s ratio=%.2f head=%r" % (tag, pr(d), d[:48]), flush=True)
        except Exception as e:
            print("AES-%s fail %s" % (tag, e), flush=True)
except Exception as e:
    print("no pycryptodome:", e, flush=True)

# 3) UnityCN / ArchiveStorage 变换（若存在可调用函数）
for fname in ("decrypt", "decrypt_block", "DecryptBlock", "transform"):
    fn = getattr(ASM, fname, None)
    if fn is None:
        continue
    for args in ((data[:4096], 0), (data[:4096],), (data[:4096], b"z4l23bh5#35h&321")):
        try:
            d = fn(*args)
            if isinstance(d, (bytes, bytearray)):
                print("ASM.%s%r ratio=%.2f head=%r" % (fname, args[1:], pr(bytes(d)), bytes(d)[:48]), flush=True)
        except Exception:
            pass

# 4) 压缩格式
for tag, fn in (("zlib", zlib.decompress), ("deflate", lambda b: zlib.decompress(b, -15))):
    try:
        d = fn(data[:1 << 20])
        print("%s ok ratio=%.2f head=%r" % (tag, pr(d), d[:48]), flush=True)
    except Exception:
        pass
import lz4.block
for off in (0, 4, 8):
    try:
        d = lz4.block.decompress(data[off:off + (1 << 20)])
        print("lz4@%d ok ratio=%.2f head=%r" % (off, pr(d), d[:48]), flush=True)
    except Exception:
        pass
