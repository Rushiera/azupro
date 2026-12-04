# -*- coding: utf-8 -*-
"""k91：解析 IL2CPP global-metadata 的 stringLiteral 表（v29+），导出全部字符串字面量。

用法：python k91_stringliteral.py <metadata> [out.json]
输出：header 字段 + 总数 + 候选 key 列表（ASCII 可打印、长度 8..64、无空白）。
"""
import json
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

path = sys.argv[1]
out_path = sys.argv[2] if len(sys.argv) > 2 else None

with open(path, "rb") as fh:
    data = fh.read()

magic, version = struct.unpack_from("<Ii", data, 0)
hdr = struct.unpack_from("<10i", data, 8)
print("magic      = 0x%08x  version = %d" % (magic, version))
print("hdr[0..9]  =", [hex(x) if x >= 0 else x for x in hdr])
print("file size  =", len(data))

stringLiteralOffset, stringLiteralSize = hdr[0], hdr[1]
stringLiteralDataOffset, stringLiteralDataSize = hdr[2], hdr[3]
print("stringLiteral   off=0x%x size=0x%x (count=%d)"
      % (stringLiteralOffset, stringLiteralSize, stringLiteralSize // 8))
print("stringLiteralData off=0x%x size=0x%x" % (stringLiteralDataOffset, stringLiteralDataSize))

count = stringLiteralSize // 8
items = []
for i in range(count):
    base = stringLiteralOffset + i * 8
    if base + 8 > len(data):
        break
    length, data_index = struct.unpack_from("<II", data, base)
    start = stringLiteralDataOffset + data_index
    blob = data[start:start + length]
    if len(blob) != length:
        continue
    items.append((i, length, blob))

print("parsed literals =", len(items))

cands = []
for i, length, blob in items:
    try:
        s = blob.decode("utf-8")
    except UnicodeDecodeError:
        continue
    if any(c in s for c in "\r\n\t\x00"):
        continue
    if not s.isprintable():
        continue
    if not (8 <= len(s) <= 64):
        continue
    if not all(c.isalnum() or c in "._-+/=@#" for c in s):
        continue
    cands.append((i, length, s))
print("ascii candidates =", len(cands))
for i, length, s in cands[:80]:
    print("  #%d len=%d  %s" % (i, length, s))

if out_path:
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump({"count": len(items),
                   "candidates": [{"index": i, "len": l, "value": s} for i, l, s in cands]},
                  fh, ensure_ascii=False, indent=1)
    print("written:", out_path)
