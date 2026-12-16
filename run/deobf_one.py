# -*- coding: utf-8 -*-
"""用已有 obf_key.hex 反解单个实抓帧，打印头部明文与体（含 protobuf 试探）。

用法：py-run deobf_one.py <req.hex> [key.hex]
"""
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

req = bytes.fromhex(open(sys.argv[1], encoding="utf-8").read().strip())
keypath = sys.argv[2] if len(sys.argv) > 2 else r"D:\Mau\WorkSpace\azupro\raw\azupro\run\obf_key.hex"
key = bytes.fromhex(open(keypath, encoding="utf-8").read().strip())

n = len(req)
v35 = n // 3 - 7
buf = bytearray(req)
for i in range(7, n):
    buf[i] ^= key[(i + v35) % len(key)]

print("frame_len=%d key_len=%d v35=%d" % (n, len(key), v35))
print("head_plain=%s" % bytes(buf[:25]).hex())
body = bytes(buf[25:])
print("body_len=%d body_hex=%s" % (len(body), body.hex()[:400]))


def read_varint(b, i):
    shift = 0
    val = 0
    while True:
        if i >= len(b):
            raise EOFError("eof")
        c = b[i]
        i += 1
        val |= (c & 0x7F) << shift
        if not c & 0x80:
            return val, i
        shift += 7
        if shift > 63:
            raise ValueError("too long")


def pb_walk(b):
    i = 0
    out = []
    while i < len(b):
        tag, i = read_varint(b, i)
        fn, wt = tag >> 3, tag & 7
        if fn == 0 or wt in (6, 7):
            return False, out, "fn=%d wt=%d @%d" % (fn, wt, i - 1)
        if wt == 0:
            v, i = read_varint(b, i)
            out.append((fn, 0, str(v)))
        elif wt == 1:
            v = b[i:i + 8]
            i += 8
            out.append((fn, 1, v.hex()))
        elif wt == 2:
            ln, i = read_varint(b, i)
            v = b[i:i + ln]
            if len(v) != ln:
                return False, out, "trunc"
            i += ln
            try:
                rep = repr(v.decode("utf-8")) if v and all(32 <= c < 127 for c in v) else "bytes%d:%s" % (len(v), v[:12].hex())
            except Exception:
                rep = "bytes%d:%s" % (len(v), v[:12].hex())
            out.append((fn, 2, rep))
        elif wt == 5:
            v = b[i:i + 4]
            i += 4
            out.append((fn, 5, v.hex()))
        else:
            return False, out, "wt%d" % wt
        if i > len(b):
            return False, out, "overrun"
        if len(out) > 60:
            return False, out, "too many"
    return True, out, ""


ok, fields, err = pb_walk(body)
print("pb ok=%s n=%d err=%s" % (ok, len(fields), err))
for f in fields[:20]:
    print("  #%d wt=%d %s" % f)
