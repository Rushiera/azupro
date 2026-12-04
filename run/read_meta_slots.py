# -*- coding: utf-8 -*-
"""读 GameAssembly.dll 里 metadataUsage 槽的初值，解码成 stringLiteral 原文。

为什么要这么做：IL2CPP 的 `qword_1910D7168` 在静态库里是元数据槽（4 字节编码值），
运行时才解析成对象指针。槽的初值 = metadataUsage 编码：
  type  = (v & 0xE0000000) >> 29   （5 = StringLiteral）
  index = (v & 0x1FFFFFFE) >> 1
拿到 index 就能从 metadata 的 stringLiteralData 取原文（同 bundle key 的取法）。

用法：py-run read_meta_slots.py <metadata> 0x1910D7168 0x1912B2E60 ...
判据：输出 `slot → type/index → 字符串`；type 非 5 时只给 type（说明是 TypeInfo/MethodDef 等）。
"""
import struct
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

DLL = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\GameAssembly.dll"
meta = sys.argv[1]
slots = [int(x, 0) for x in sys.argv[2:]]

# --- PE 段表 ---
raw = open(DLL, "rb").read()
pe = struct.unpack_from("<I", raw, 0x3C)[0]
nsec = struct.unpack_from("<H", raw, pe + 6)[0]
optsz = struct.unpack_from("<H", raw, pe + 20)[0]
base = struct.unpack_from("<Q", raw, pe + 24 + 24)[0]
secs = []
off = pe + 24 + optsz
for i in range(nsec):
    s = off + i * 40
    name = raw[s:s + 8].rstrip(b"\0").decode("ascii", "replace")
    vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", raw, s + 8)
    secs.append((name, vaddr, vsize, rawptr, rawsize))
print("imagebase=0x%X  sections=%d" % (base, nsec))
for n, va, vs, rp, rs in secs:
    print("   %-10s vaddr=0x%08X vsize=0x%08X rawptr=0x%08X rawsize=0x%08X" % (n, va, vs, rp, rs))


def va2off(va):
    rva = va - base
    for n, sva, vs, rp, rs in secs:
        if sva <= rva < sva + max(vs, rs):
            return rp + (rva - sva)
    return None


# --- metadata stringLiteral 表 ---
md = open(meta, "rb").read()
sl_off, sl_size, sld_off, _ = struct.unpack_from("<4i", md, 8)
count = sl_size // 8
print("literals=%d" % count)

for va in slots:
    o = va2off(va)
    if o is None:
        print("0x%X  -> 段外" % va)
        continue
    v32 = struct.unpack_from("<I", raw, o)[0]
    v64 = struct.unpack_from("<Q", raw, o)[0]
    t = (v32 & 0xE0000000) >> 29
    idx = (v32 & 0x1FFFFFFE) >> 1
    line = "0x%X  off=0x%X  u32=0x%08X u64=0x%016X  type=%d index=%d" % (va, o, v32, v64, t, idx)
    if t == 5 and 0 <= idx < count:
        b = sl_off + idx * 8
        ln, di = struct.unpack_from("<II", md, b)
        blob = md[sld_off + di: sld_off + di + ln]
        try:
            line += "  -> %r" % blob.decode("utf-8")
        except UnicodeDecodeError:
            line += "  -> %r" % blob
    print(line)
