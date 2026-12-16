# -*- coding: utf-8 -*-
"""反解两份实抓 5001 请求（Translator XOR），列全部 protobuf 字段，定位 clientPublicKey。

用法：py-run analyze_5001_fields.py
输出：每个包里 32 字节 bytes 字段（候选 clientPublicKey）+ 两会话差异字段。
"""
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = r"D:\Mau\WorkSpace\azupro\raw\azupro\run"
KEY = bytes.fromhex(open(BASE + r"\obf_key.hex", encoding="utf-8").read().strip())


def deobf(buf):
    v35 = len(buf) // 3 - 7
    b = bytearray(buf)
    for i in range(7, len(b)):
        b[i] ^= KEY[(i + v35) % len(KEY)]
    return bytes(b)


def read_varint(b, i):
    shift = 0
    val = 0
    while True:
        if i >= len(b):
            raise EOFError("varint eof")
        c = b[i]
        i += 1
        val |= (c & 0x7F) << shift
        if not c & 0x80:
            return val, i
        shift += 7
        if shift > 63:
            raise ValueError("varint too long")


def pb_walk(b):
    i = 0
    out = []
    while i < len(b):
        tag, i = read_varint(b, i)
        fn, wt = tag >> 3, tag & 7
        if fn == 0 or wt in (6, 7):
            return out, "bad tag fn=%d wt=%d@%d" % (fn, wt, i - 1)
        if wt == 0:
            v, i = read_varint(b, i)
            out.append((fn, 0, v))
        elif wt == 1:
            v = b[i:i + 8]
            i += 8
            out.append((fn, 1, v))
        elif wt == 2:
            ln, i = read_varint(b, i)
            v = b[i:i + ln]
            if len(v) != ln:
                return out, "trunc fn=%d want %d got %d" % (fn, ln, len(v))
            i += ln
            out.append((fn, 2, v))
        elif wt == 5:
            v = b[i:i + 4]
            i += 4
            out.append((fn, 5, v))
        else:
            return out, "wt %d" % wt
    return out, ""


def show(path):
    raw = bytes.fromhex(open(path, encoding="utf-8").read().strip())
    plain = deobf(raw)
    ln = int.from_bytes(plain[0:4], "big")
    flag = plain[4]
    mid = int.from_bytes(plain[5:7], "big")
    fields, err = pb_walk(plain[25:])
    print("== %s: raw=%d len=%d flag=%d msgId=%d fields=%d err=%r" % (
        path.rsplit("\\", 1)[-1], len(raw), ln, flag, mid, len(fields), err))
    out = []
    for fn, wt, v in fields:
        if wt == 2:
            rep = repr(v.decode("utf-8", "replace")) if all(32 <= c < 127 for c in v) else "bytes%d:%s" % (len(v), v.hex())
        elif wt == 0:
            rep = str(v)
        else:
            rep = v.hex()
        out.append((fn, wt, rep))
        print("  #%-3d wt=%d %s" % (fn, wt, rep[:110]))
    # 32 字节 bytes 字段 = clientPublicKey 候选
    cand = [(fn, rep) for fn, wt, rep in out if wt == 2 and rep.startswith("bytes32:")]
    print("  -> 32B bytes 候选: %r" % (cand,))
    return {fn: (wt, rep) for fn, wt, rep in out}


a = show(BASE + r"\req_5001.hex")
b = show(BASE + r"\req_5001_s2.hex")
diff = []
for fn in sorted(set(a) | set(b)):
    if a.get(fn) != b.get(fn):
        diff.append((fn, a.get(fn), b.get(fn)))
print("== 两会话差异字段: %d 个" % len(diff))
for fn, va, vb in diff:
    print("  #%d: %r -> %r" % (fn, va, vb))
