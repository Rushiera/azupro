# -*- coding: utf-8 -*-
"""从解密后的 global-metadata.dat 里取 string literal 表，对长度 16 的字面量做
UnityCN key 验证（AES-ECB(k).encrypt(key_sig) XOR data_sig == b"#$unity3dchina!@"）。

为什么这条路：YooAssets.Initialize 的 `SetAssetBundleDecryptKey([0x11214C88])`
读的是一个 IL2CPP 元数据槽（string literal / 静态字段），key 大概率是**硬编码字面量**，
字面量表就在 metadata 里 —— 比全文件扫 \w{16} 精准一个量级。
"""
import struct
import sys

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

KEY_SIG = b"q.M*Q6M+G#`}`^<4"
DATA_SIG = b"j\xea\x96\xacB\x9d\x18Q\x8f\xb2=O\xf7\xac>O"
SIG = b"#$unity3dchina!@"
META = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\global-metadata.decrypted.dat"


def check(kb):
    if len(kb) != 16:
        return False
    try:
        enc = Cipher(algorithms.AES(kb), modes.ECB()).encryptor().update(KEY_SIG)
    except Exception:
        return False
    return bytes(x ^ y for x, y in zip(DATA_SIG, enc)) == SIG


def main():
    data = open(META, "rb").read()
    sanity, version = struct.unpack_from("<II", data, 0)
    sl_off, sl_size, sld_off, sld_size = struct.unpack_from("<iiii", data, 8)
    print("sanity=%#x version=%d stringLiteral(off=%#x size=%d) data(off=%#x size=%d)"
          % (sanity, version, sl_off, sl_size, sld_off, sld_size), flush=True)
    if sl_off <= 0 or sl_size <= 0:
        print("ERR|BAD_HEADER")
        return
    n = sl_size // 8
    len16 = []
    hits = []
    for i in range(n):
        ln, di = struct.unpack_from("<II", data, sl_off + i * 8)
        if ln == 16:
            s = data[sld_off + di:sld_off + di + ln]
            len16.append(s)
            if check(s):
                hits.append(s)
    print("entries=%d len16=%d hits=%d" % (n, len(len16), len(hits)), flush=True)
    for h in hits:
        print("  HIT %r hex=%s" % (h, h.hex()), flush=True)
    if len16:
        print("first len16 samples:", [s for s in len16[:20]], flush=True)
    if hits:
        with open(r"D:\Mau\WorkSpace\azupro\raw\azupro\run\bundle_key.txt", "w", encoding="utf-8") as f:
            f.write(hits[0].hex() + "\n")
        print("written run/bundle_key.txt")
    else:
        print("NOT FOUND in string literals")


main()
