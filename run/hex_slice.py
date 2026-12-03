# -*- coding: utf-8 -*-
"""hex 切片：取 src 的 [skip, skip+count) 写到 out。

用法：py-run hex_slice.py <src.hex> <skip> <count> <out.hex>
"""
import sys

src, skip, count, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
data = bytes.fromhex(open(src, encoding="utf-8").read().strip())
seg = data[skip:skip + count] if count > 0 else data[skip:]
open(out, "w", encoding="utf-8").write(seg.hex())
print("src=%d seg=%d %s -> %s" % (len(data), len(seg), seg[:16].hex(), out))
