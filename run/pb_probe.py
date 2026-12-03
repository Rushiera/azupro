# -*- coding: utf-8 -*-
"""protobuf 结构探针：对一段 hex 尝试多个起始偏移，报告能否完整解析与字段清单。

用法：py-run pb_probe.py <hexfile> [max_off]
"""
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

path = sys.argv[1]
max_off = int(sys.argv[2]) if len(sys.argv) > 2 else 24
skip = int(sys.argv[3]) if len(sys.argv) > 3 else 0
data = bytes.fromhex(open(path, encoding="utf-8").read().strip().replace("\n", ""))[skip:]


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


def walk(b, off):
    """返回 (ok, fields, err)。fields = [(field_no, wiretype, value_repr)]"""
    i = off
    out = []
    while i < len(b):
        try:
            tag, i = read_varint(b, i)
        except Exception as e:
            return False, out, "tag:%s@%d" % (e, i)
        fn = tag >> 3
        wt = tag & 7
        if fn == 0:
            return False, out, "field0@%d" % (i - 1)
        if wt == 6 or wt == 7:
            return False, out, "wiretype%d@%d" % (wt, i - 1)
        try:
            if wt == 0:
                v, i = read_varint(b, i)
                out.append((fn, 0, v))
            elif wt == 1:
                v = b[i:i + 8]
                i += 8
                out.append((fn, 1, v.hex()))
            elif wt == 2:
                ln, i = read_varint(b, i)
                v = b[i:i + ln]
                if len(v) != ln:
                    return False, out, "trunc len@%d want%d got%d" % (i, ln, len(v))
                i += ln
                try:
                    s = v.decode("utf-8")
                    rep = repr(s) if all(32 <= ord(c) < 127 for c in s) else "bytes%d:%s" % (len(v), v[:16].hex())
                except Exception:
                    rep = "bytes%d:%s" % (len(v), v[:16].hex())
                out.append((fn, 2, rep))
            elif wt == 5:
                v = b[i:i + 4]
                i += 4
                out.append((fn, 5, v.hex()))
            else:
                return False, out, "wt%d@%d" % (wt, i - 1)
        except EOFError:
            return False, out, "eof@%d" % i
        if len(out) > 400:
            return False, out, "too many fields"
    return True, out, ""


print("len=%d" % len(data))
for off in range(0, min(max_off, len(data))):
    ok, fields, err = walk(data, off)
    tag = "OK " if ok else "   "
    print("%s off=%2d n=%2d err=%s" % (tag, off, len(fields), err))
    if ok:
        for f in fields[:20]:
            print("      #%d wt=%d %s" % (f[0], f[1], f[2]))
