# -*- coding: utf-8 -*-
"""两份 hex 逐字节比对：给差异数、首差偏移、相同前缀长度。

用法：py-run hex_cmp.py <a.hex> <b.hex> [skip]
"""
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

a = bytes.fromhex(open(sys.argv[1], encoding="utf-8").read().strip())
b = bytes.fromhex(open(sys.argv[2], encoding="utf-8").read().strip())
skip = int(sys.argv[3]) if len(sys.argv) > 3 else 0
a, b = a[skip:], b[skip:]
n = min(len(a), len(b))
diff = [i for i in range(n) if a[i] != b[i]]
prefix = 0
while prefix < n and a[prefix] == b[prefix]:
    prefix += 1
print("len a=%d b=%d cmp=%d diff=%d prefix=%d" % (len(a), len(b), n, len(diff), prefix))
if diff:
    print("first diff at %d: a=%02x b=%02x" % (diff[0], a[diff[0]], b[diff[0]]))
    print("diff range: %d..%d" % (diff[0], diff[-1]))
    print("a[%d:%d]=%s" % (max(0, diff[0] - 4), diff[0] + 12, a[max(0, diff[0] - 4):diff[0] + 12].hex()))
    print("b[%d:%d]=%s" % (max(0, diff[0] - 4), diff[0] + 12, b[max(0, diff[0] - 4):diff[0] + 12].hex()))
    print("xor first 16: %s" % bytes(a[i] ^ b[i] for i in diff[:16]).hex())
