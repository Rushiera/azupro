# -*- coding: utf-8 -*-
"""在 GameAssembly.dll 里找 call rel32 到指定 RVA 的所有调用点。

il2cpp 段：vaddr 0x15CE000 / rawptr 0x15CCE00（差 0x1200）。
用法：py-run find_calls.py <dll> <target_rva_hex> [max]
"""
import struct
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

path = sys.argv[1]
target = int(sys.argv[2], 16)
limit = int(sys.argv[3]) if len(sys.argv) > 3 else 20

SEC_VADDR = 0x15CE000
SEC_RAW = 0x15CCE00
DELTA = SEC_VADDR - SEC_RAW

data = open(path, "rb").read()
print("file=%d" % len(data))
hits = []
i = SEC_RAW
end = len(data) - 5
while i < end:
    j = data.find(b"\xe8", i)
    if j < 0:
        break
    rel = struct.unpack_from("<i", data, j + 1)[0]
    call_rva = j + DELTA + 5
    if call_rva + rel == target:
        hits.append(call_rva)
        if len(hits) >= limit:
            break
    i = j + 1
print("target=0x%x hits=%d" % (target, len(hits)))
for h in hits:
    print("  call at rva=0x%x" % h)
