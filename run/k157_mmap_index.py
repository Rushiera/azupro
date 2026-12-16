# -*- coding: utf-8 -*-
"""k157：整卷解 MMap 容器 + 解析表索引（#102 收口主脚本）。

格式（k156 实测）：
  [0:8]   8 B 前缀
  [8:4120] AES-CBC/PKCS7(4112 B) → 4096 B encryptKeys（s_AesKey/s_AesIv，runtime 实读）
  [4120:] XOR 区（MMapEncrypter.Decrypt：bytes[i] ^= key[(p+i+key[((p+i)>>12)&0xFF]) & 0xFFF]，p 为文件绝对偏移）
索引（k156 头部观察）：u32 count / 然后 { u32 nameLen · name · u32 offset · u32 size } * count
用法：py-run workspace:azupro/raw/azupro/run/k157_mmap_index.py
"""
import os
import re
import struct
import sys

from Crypto.Cipher import AES

TARGET = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\.res\raw_streaming_package\BundleFiles\btcfsjbn698b2kvzuoww9w.r"
KEY = bytes.fromhex("c622794f63860f3c6e18132e2f08892aff235ae89110595c1f1e3092c81cf297")
IV = bytes.fromhex("9774562a1898c9f71b4a3a0af29edfeb")
CONTENT = 4120
OUTDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "raw", "table-decoded")


def u32(b, off):
    return struct.unpack_from("<I", b, off)[0]


def xor_decode(buf, keys, position_base):
    out = bytearray(len(buf))
    for i in range(len(buf)):
        p = position_base + i
        out[i] = buf[i] ^ keys[(p + keys[(p >> 12) & 0xFF]) & 0xFFF]
    return bytes(out)


def main():
    data = open(TARGET, "rb").read()
    ct = data[8:8 + 4112]
    pt = AES.new(KEY, AES.MODE_CBC, IV).decrypt(ct)
    if pt[-1] != 16 or pt[-16:] != b"\x10" * 16:
        print("AES_PAD_FAIL", pt[-1])
        return 2
    keys = pt[:4096]
    body = data[CONTENT:]
    print("decoding %d bytes ..." % len(body))
    dec = xor_decode(body, keys, CONTENT)
    os.makedirs(OUTDIR, exist_ok=True)
    open(os.path.join(OUTDIR, "content.bin"), "wb").write(dec)

    count = u32(dec, 0)
    print("count=%d head=%s" % (count, dec[:32].hex()))
    pos = 4
    entries = []
    ok = True
    for i in range(count):
        if pos + 4 > len(dec):
            ok = False
            break
        nlen = u32(dec, pos)
        pos += 4
        if nlen <= 0 or nlen > 128:
            print("BAD_NLEN i=%d nlen=%d pos=%d" % (i, nlen, pos))
            ok = False
            break
        name = dec[pos:pos + nlen]
        pos += nlen
        if pos + 8 > len(dec):
            ok = False
            break
        off = u32(dec, pos)
        size = u32(dec, pos + 4)
        pos += 8
        entries.append((name.decode("latin-1"), off, size))
    print("parsed=%d pos_end=%d ok=%s" % (len(entries), pos, ok))
    for e in entries[:8]:
        print("  %-32s off=%-10d size=%d" % e)
    hit = [e for e in entries if e[0].lower() in
           ("scene_mode", "world_city", "game", "world_area", "world_borthpos", "home", "lang_common")]
    print("targets=%s" % hit)
    # offsets 是否落在索引之后
    if entries:
        mn = min(e[1] for e in entries)
        print("min_off=%d index_end=%d" % (mn, pos))
    # 取样解一张表
    for name, off, size in (hit or entries[:3]):
        for base in (off, off + pos, off + CONTENT):
            if base < 0 or base + 64 > len(dec):
                continue
            print("== %s base=%d size=%d head=%s" % (name, base, size, dec[base:base + 48].hex()))
            print("   ascii=%s" % "".join(chr(c) if 32 <= c < 127 else "." for c in dec[base:base + 96]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
