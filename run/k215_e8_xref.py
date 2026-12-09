# -*- coding: utf-8 -*-
"""在 GameAssembly.dll 的全部可执行节（.text + il2cpp）里找 `E8 rel32` 直接调用指定 RVA 的位置。

用途：判某个（可能被内联的）方法是否还有调用者；例如 ChannelBase.set_SocketConnectTimeOut /
NetManager.get_TcpSocketTimeout。无命中 = 无直接调用（可能内联，或确实没人用）。

用法：python k215_e8_xref.py <dll> <target_rva_hex> [target_rva_hex ...]
输出：每行 `SRC  call -> TARGET`；末行 `TOTAL=<n>`。
"""
import sys

import pefile

if len(sys.argv) < 3:
    print("usage: k215_e8_xref.py <dll> <target_rva_hex> [more...]")
    raise SystemExit(2)

dll = sys.argv[1]
tset = {int(a, 16) for a in sys.argv[2:]}

pe = pefile.PE(dll, fast_load=True)
IMAGE_SCN_MEM_EXECUTE = 0x20000000

hits = 0
for sec in pe.sections:
    name = sec.Name.rstrip(b"\x00").decode("latin1")
    if not (sec.Characteristics & IMAGE_SCN_MEM_EXECUTE):
        continue
    if sec.SizeOfRawData == 0:
        continue
    base_rva = sec.VirtualAddress
    size = sec.SizeOfRawData
    with open(dll, "rb") as fh:
        fh.seek(sec.PointerToRawData)
        blob = fh.read(size)
    print("SCAN %s vaddr=%08x size=%08x" % (name, base_rva, size))
    i = 0
    while True:
        j = blob.find(b"\xe8", i)
        if j < 0:
            break
        i = j + 1
        if j + 5 > size:
            break
        rel = int.from_bytes(blob[j + 1:j + 5], "little", signed=True)
        src = base_rva + j
        dst = src + 5 + rel
        if dst in tset:
            print("%08x  call -> %08x" % (src, dst))
            hits += 1

print("TOTAL=%d" % hits)
