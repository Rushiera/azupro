# -*- coding: utf-8 -*-
"""k153：离线解析 GameAssembly.dll 中 MMapEncrypter cctor 引用的 RuntimeFieldHandle，
尝试定位 s_AesKey/s_AesIv 的初始化数据（不依赖游戏进程）。

VA：s_AesKey handle = 0x19109A4E8 · s_AesIv handle = 0x1910976C8 · EncryptKeysPath = 0x19112C200
用法：py-run workspace:azupro/raw/azupro/run/k153_pe_fieldhandle.py
"""
import os
import struct
import sys

DLL = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\GameAssembly.dll"


def main():
    f = open(DLL, "rb")
    f.seek(0)
    dos = f.read(0x40)
    e_lfanew = struct.unpack_from("<I", dos, 0x3C)[0]
    f.seek(e_lfanew)
    pe = f.read(0x18)
    if pe[:4] != b"PE\x00\x00":
        print("NOT_PE")
        return 2
    nsec = struct.unpack_from("<H", pe, 6)[0]
    opt_size = struct.unpack_from("<H", pe, 0x14)[0]
    opt = f.read(opt_size)
    magic = struct.unpack_from("<H", opt, 0)[0]
    image_base = struct.unpack_from("<Q", opt, 24)[0] if magic == 0x20B else struct.unpack_from("<I", opt, 28)[0]
    size_image = struct.unpack_from("<I", opt, 56)[0]
    print("magic=%x base=%x size_image=%x nsec=%d" % (magic, image_base, size_image, nsec))
    secs = []
    f.seek(e_lfanew + 0x18 + opt_size)
    for i in range(nsec):
        s = f.read(40)
        name = s[:8].rstrip(b"\x00").decode("latin-1")
        vsize, va, rsize, rptr = struct.unpack_from("<IIII", s, 8)
        secs.append((name, va, vsize, rptr, rsize))
        print("  %-8s va=%08x vsize=%08x rptr=%08x rsize=%08x" % (name, va, vsize, rptr, rsize))

    def va2off(va):
        rva = va - image_base
        for name, sva, vsize, rptr, rsize in secs:
            if sva <= rva < sva + max(vsize, rsize):
                off = rptr + (rva - sva)
                if off < rptr + rsize:
                    return off
        return None

    def read_va(va, n):
        off = va2off(va)
        if off is None:
            return None
        f.seek(off)
        return f.read(n)

    def read_q(va):
        b = read_va(va, 8)
        return struct.unpack("<Q", b)[0] if b and len(b) == 8 else None

    def read_cstr(va, maxn=128):
        off = va2off(va)
        if off is None:
            return None
        f.seek(off)
        raw = f.read(maxn)
        z = raw.find(b"\x00")
        return raw[:z].decode("utf-8", "replace") if z >= 0 else raw.decode("latin-1", "replace")

    for tag, va, size in (("s_AesKey_handle", 0x19109A4E8, 32),
                          ("s_AesIv_handle", 0x1910976C8, 16),
                          ("EncryptKeysPath", 0x19112C200, 0)):
        print("== %s va=%x" % (tag, va))
        q = read_q(va)
        print("   qword = %s" % (hex(q) if q is not None else "OUT_OF_SECTION"))
        if q and image_base <= q < image_base + size_image:
            raw = read_va(q, 64)
            print("   @q = %s" % (raw.hex() if raw else "?"))
            # 当作 FieldInfo: name / type / parent / offset / token
            try:
                name_p, type_p, parent_p, field_off, token = struct.unpack_from("<QQQII", raw, 0)
                print("   FieldInfo? name=%s type=%x parent=%x offset=%d token=%08x"
                      % (read_cstr(name_p, 96), type_p, parent_p, field_off, token))
            except Exception as e:
                print("   FieldInfo parse err", e)
            # 当作 byte[]: len at +0x18, data at +0x20
            if raw and len(raw) >= 0x20 + size:
                ln = struct.unpack_from("<Q", raw, 0x18)[0]
                print("   as byte[]? len=%d data=%s" % (ln, raw[0x20:0x20 + size].hex()))
        elif q:
            print("   q 不在镜像内（可能是 RVA / 其它）")
    f.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
