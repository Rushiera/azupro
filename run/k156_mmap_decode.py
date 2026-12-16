# -*- coding: utf-8 -*-
"""k156：用运行时读到的 s_AesKey/s_AesIv 离线解 MMap 容器（#102 主刀）。

key = c622794f...（32 B，runtime 实读）· iv = 9774562a...（16 B）
步骤：① AES-CBC/PKCS7 解头部 4112 B → 4096 B encryptKeys
      ② 用 encryptKeys 按 MMapEncrypter 算法解 @4120 内容
      ③ 扫可读串（表名 / 列名）
用法：py-run workspace:azupro/raw/azupro/run/k156_mmap_decode.py
"""
import os
import re
import struct
import sys

from Crypto.Cipher import AES

TARGET = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\.res\raw_streaming_package\BundleFiles\btcfsjbn698b2kvzuoww9w.r"
KEY = bytes.fromhex("c622794f63860f3c6e18132e2f08892aff235ae89110595c1f1e3092c81cf297")
IV = bytes.fromhex("9774562a1898c9f71b4a3a0af29edfeb")
RUN = os.path.dirname(os.path.abspath(__file__))


def xor_decode(buf, keys, position_base):
    out = bytearray(buf)
    n = len(out)
    for i in range(n):
        p = position_base + i
        out[i] ^= keys[(p + keys[(p >> 12) & 0xFF]) & 0xFFF]
    return bytes(out)


def main():
    data = open(TARGET, "rb").read()
    print("file=%d head=%s" % (len(data), data[:16].hex()))
    key4096 = None
    for start in range(0, 40, 4):
        ct = data[start:start + 4112]
        if len(ct) != 4112:
            continue
        pt = AES.new(KEY, AES.MODE_CBC, IV).decrypt(ct)
        pad = pt[-1]
        ok = 1 <= pad <= 16 and pt[-pad:] == bytes([pad]) * pad
        print("aes start=%d pad=%d ok=%s pt0=%s" % (start, pad, ok, pt[:32].hex()))
        if ok:
            key4096 = pt[:4096]
            if pad != 16:
                print("  warn: unpadded len=%d" % (4112 - pad))
    if key4096 is None:
        print("NO_AES_KEY")
        return 2
    print("key4096 head=%s tail=%s" % (key4096[:32].hex(), key4096[-32:].hex()))

    # 内容起点候选
    for base in (4120, 0, 4112, 4128):
        seg = data[base:base + 4096]
        if len(seg) < 64:
            continue
        for pbase in (base, 0):
            out = xor_decode(seg[:2048], key4096, pbase)
            printable = sum(1 for c in out if 32 <= c < 127 or c in (9, 10, 13))
            ascii = "".join(chr(c) if 32 <= c < 127 else "." for c in out[:160])
            print("xor base=%d pbase=%d printable=%d/2048" % (base, pbase, printable))
            print("  head=%s" % out[:64].hex())
            print("  ascii=%s" % ascii)
            # 可读串
            strs = re.findall(rb"[\x20-\x7e]{6,}", out[:2048])
            if strs:
                print("  strings=%s" % [s.decode("latin-1") for s in strs[:12]])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
