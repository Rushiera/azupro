# -*- coding: utf-8 -*-
"""按文件偏移读一段字节（hex + 可打印预览）。只读。

用法：py-run read_at.py <file> <offset_hex> [len]
"""
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

path = sys.argv[1]
off = int(sys.argv[2], 16)
ln = int(sys.argv[3]) if len(sys.argv) > 3 else 16
with open(path, "rb") as f:
    f.seek(off)
    b = f.read(ln)
print("file=%s off=0x%x len=%d" % (path, off, len(b)))
print("hex:", b.hex())
print("qwords:", [hex(int.from_bytes(b[i:i + 8], "little")) for i in range(0, len(b) - 7, 8)])
