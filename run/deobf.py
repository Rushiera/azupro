# -*- coding: utf-8 -*-
"""从运行时 peek 到的 Translator 密钥字符串 + 实抓请求包，反解混淆并验证。

Translator.Obfuscate（IDA 伪代码 0x50CA170 / UnPackHeader 0x50CB1E0）：
    for i in [7, len-1]:  buf[i] ^= key[(i + len/3 - 7) % key.Length]
头部 25 字节：4 len + 1 flag + 2 msgId + 2 + 4 + 4 + 8；body 从 25 开始。

用法：py-run deobf.py <peek.hex> <req.hex>
"""
import base64
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

peek_lines = [l.strip() for l in open(sys.argv[1], encoding="utf-8").read().splitlines() if l.strip()]
req = bytes.fromhex(open(sys.argv[2], encoding="utf-8").read().strip())

# 第一段 peek 前 12 字节是对象头（klass 8 + monitor 4），其后是 UTF-16LE 字符；第二段全是字符
chars = []
for idx, h in enumerate(peek_lines):
    b = bytes.fromhex(h)
    if idx == 0:
        b = b[20:]  # Il2CppString: klass(8) + monitor(8) + length(4) + chars
    chars.append(b.decode("utf-16-le", "replace"))
s = "".join(chars)
print("string_len_raw=%d head=%r" % (len(s), s[:24]))

# 字符串对象的 length 字段（第一段 offset 16..20）= 172
obj = bytes.fromhex(peek_lines[0])
declared = int.from_bytes(obj[16:20], "little")
print("declared_len=%d" % declared)
s = s[:declared]
print("string=%r" % s)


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
        try:
            tag, i = read_varint(b, i)
        except Exception as e:
            return False, out, "tag:%s@%d" % (e, i)
        fn, wt = tag >> 3, tag & 7
        if fn == 0 or wt in (6, 7):
            return False, out, "fn=%d wt=%d@%d" % (fn, wt, i - 1)
        if wt == 0:
            try:
                v, i = read_varint(b, i)
            except Exception as e:
                return False, out, "varint:%s" % e
            out.append((fn, 0, str(v)))
        elif wt == 1:
            v = b[i:i + 8]
            i += 8
            out.append((fn, 1, v.hex()))
        elif wt == 2:
            try:
                ln, i = read_varint(b, i)
            except Exception as e:
                return False, out, "len:%s" % e
            v = b[i:i + ln]
            if len(v) != ln:
                return False, out, "trunc want%d got%d" % (ln, len(v))
            i += ln
            try:
                rep = repr(v.decode("utf-8")) if all(32 <= c < 127 for c in v) else "bytes%d:%s" % (len(v), v[:12].hex())
            except Exception:
                rep = "bytes%d:%s" % (len(v), v[:12].hex())
            out.append((fn, 2, rep))
        elif wt == 5:
            v = b[i:i + 4]
            i += 4
            out.append((fn, 5, v.hex()))
        else:
            return False, out, "wt%d@%d" % (wt, i - 1)
        if i > len(b):
            return False, out, "overrun@%d" % i
        if len(out) > 300:
            return False, out, "too many"
    return True, out, ""


cands = {
    "b64": base64.b64decode(s + "=" * ((4 - len(s) % 4) % 4)),
    "utf8": s.encode("utf-8"),
}
for name, key in cands.items():
    print("-- key(%s) len=%d head=%s" % (name, len(key), key[:16].hex()))
    if name == "b64" and len(key) == 127:
        open(r"D:\Mau\WorkSpace\azupro\raw\azupro\run\obf_key.hex", "w", encoding="utf-8").write(key.hex())
        print("   wrote run/obf_key.hex")
    v35 = len(req) // 3 - 7
    for L in range(1, len(key) + 1):
        buf = bytearray(req)
        for i in range(7, len(buf)):
            buf[i] ^= key[(i + v35) % L]
        ok, fields, err = pb_walk(bytes(buf[25:]))
        if ok and len(fields) >= 3:
            print("   L=%d OK fields=%d body=%s" % (L, len(fields), bytes(buf[25:57]).hex()))
            for f in fields[:14]:
                print("      #%d wt=%d %s" % f)
            print("   plaintext_head=%r" % bytes(buf[7:25]).hex())
