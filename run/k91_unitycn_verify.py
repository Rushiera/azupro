# -*- coding: utf-8 -*-
"""k91：UnityCN 签名校验（扫偏移 + 双向对照）。

用法：python k91_unitycn_verify.py <bundle> <key> [key...]
判据：AES-ECB(keybytes, key_sig) XOR data_sig == b"#$unity3dchina!@"（任一偏移命中即成立）
扫描：header 尾 0x28..0x48 每个起点；并试「向量互换」变体。
"""
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from Crypto.Cipher import AES

SIG = b"#$unity3dchina!@"


def parse_header(buf):
    pos = 0
    sig = buf[pos:pos + 8]
    pos += 8
    (version,) = struct.unpack_from(">I", buf, pos)
    pos += 4

    def cstr(p):
        end = buf.index(b"\x00", p)
        return buf[p:end].decode("latin1"), end + 1

    uv, pos = cstr(pos)
    ur, pos = cstr(pos)
    (size,) = struct.unpack_from(">q", buf, pos)
    pos += 8
    (bc,) = struct.unpack_from(">I", buf, pos)
    pos += 4
    (bu,) = struct.unpack_from(">I", buf, pos)
    pos += 4
    (flags,) = struct.unpack_from(">I", buf, pos)
    pos += 4
    return {"sig": sig, "version": version, "unity_version": uv, "unity_revision": ur,
            "size": size, "blocks_info_csize": bc, "blocks_info_usize": bu,
            "flags": flags, "pos": pos}


path = sys.argv[1]
keys = sys.argv[2:]

with open(path, "rb") as fh:
    buf = fh.read(0x800)

h = parse_header(buf)
print("header =", {k: (v.decode("latin1") if isinstance(v, bytes) else v) for k, v in h.items()})
print("UnityCN flag 0x400 =", bool(h["flags"] & 0x400))
print("file first 0x90:")
for base in range(0, 0x90, 16):
    chunk = buf[base:base + 16]
    print("  %04x  %-47s  %s" % (base, " ".join("%02x" % c for c in chunk),
                                 "".join(chr(c) if 32 <= c < 127 else "." for c in chunk)))

hits = 0
for start in range(h["pos"] - 4, h["pos"] + 0x24):
    if start < 0:
        continue
    for layout, (o1, o2, o3, o4) in (("A", (start + 16, start + 32, start + 48, start + 64)),
                                     ("B", (start + 16, start + 32, start + 32, start + 16))):
        data_sig = buf[o3:o3 + 16]
        key_sig = buf[o4:o4 + 16]
        if len(data_sig) < 16 or len(key_sig) < 16:
            continue
        for k in keys:
            kb = k.encode("utf-8")
            if len(kb) != 16:
                continue
            enc = AES.new(kb, AES.MODE_ECB).encrypt(key_sig)
            got = bytes(a ^ b for a, b in zip(data_sig, enc))
            if got == SIG:
                hits += 1
                print("MATCH  start=0x%02x layout=%s key=%r  data_sig@0x%02x key_sig@0x%02x"
                      % (start, layout, k, o3, o4))
print("total matches =", hits)
