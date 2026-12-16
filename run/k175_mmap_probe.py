# -*- coding: utf-8 -*-
"""k175_mmap_probe.py —— 任意 MMap 容器的离线探针（AES 头 + XOR 内容 + 头解析）。

依据：D-静态反编译面/12 §二十六 —— 容器 = [8 B 前缀][4112 B AES-CBC/PKCS7 → 4096 B keys]
       [@4120 起 XOR：out[i] = data[p+i] ^ keys[(p+i + keys[((p+i)>>12)&0xFF]) & 0xFFF]]
       s_AesKey/s_AesIv 全局共用（MMapEncrypter static_fields，k155 运行时实读）。

用法：
  py-run workspace:azupro/raw/azupro/run/k175_mmap_probe.py <文件绝对路径>
  py-run ... <file> --limit 8192        # 只解前 8 KB 内容（探形状）
  py-run ... <file> --out <path>       # 整卷解码落盘（谨慎：大文件）
  py-run ... <file> --strs 6           # 解出内容里列 >=6 字符的可读串（前 40 条）

判据：AES pad 合法 + 解出内容可读串率显著 → 该文件是 MMap 容器。
边界：只读源文件；--out 才写盘。
"""
import os
import re
import struct
import sys

from Crypto.Cipher import AES

KEY = bytes.fromhex("c622794f63860f3c6e18132e2f08892aff235ae89110595c1f1e3092c81cf297")
IV = bytes.fromhex("9774562a1898c9f71b4a3a0af29edfeb")

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def xor_decode(buf, keys, position_base):
    out = bytearray(buf)
    n = len(out)
    for i in range(n):
        p = position_base + i
        out[i] ^= keys[(p + keys[(p >> 12) & 0xFF]) & 0xFFF]
    return bytes(out)


def be32(b, o):
    return struct.unpack_from(">I", b, o)[0]


def le32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def main(argv):
    if not argv:
        print("usage: k175_mmap_probe.py <file> [--limit N] [--out path] [--strs N] [--head]")
        return 2
    path = argv[0]
    limit = 4096
    out_path = None
    minstr = 6
    if "--limit" in argv:
        limit = int(argv[argv.index("--limit") + 1])
    if "--out" in argv:
        out_path = argv[argv.index("--out") + 1]
    if "--strs" in argv:
        minstr = int(argv[argv.index("--strs") + 1])

    data = open(path, "rb").read()
    print("file=%s size=%d" % (os.path.basename(path), len(data)))
    print("head16=%s" % data[:16].hex(" "))

    key4096 = None
    best = None
    for start in range(0, 41, 4):
        ct = data[start:start + 4112]
        if len(ct) != 4112:
            continue
        pt = AES.new(KEY, AES.MODE_CBC, IV).decrypt(ct)
        pad = pt[-1]
        ok = 1 <= pad <= 16 and pt[-pad:] == bytes([pad]) * pad
        if ok:
            print("AES ok: start=%d pad=%d" % (start, pad))
            if best is None:
                best = (start, pt[:4096])
            key4096 = pt[:4096]
    if key4096 is None:
        print("NO_AES_KEY（不是 MMap 容器，或 key 变了）")
        return 2
    start, key4096 = best
    print("key4096 head=%s" % key4096[:32].hex(" "))

    base = start + 4112
    n = min(len(data) - base, limit)
    if n <= 0:
        print("NO_CONTENT")
        return 2
    seg = data[base:base + n]
    print("content_base=%d len=%d" % (base, n))

    # 两种 pbase 假设各试
    for pbase in (base, 0):
        out = xor_decode(seg[:min(n, 2048)], key4096, pbase)
        printable = sum(1 for c in out if 32 <= c < 127 or c in (9, 10, 13))
        try:
            dec = out.decode("utf-8", errors="replace")
            bad = dec.count("�")
        except Exception:
            bad = 9999
        print("pbase=%-6d printable=%d/%d utf8_bad=%d head16=%s"
              % (pbase, printable, len(out), bad, out[:16].hex(" ")))
        print("    as u32 LE: %s" % [le32(out, i) for i in range(0, 16, 4)])

    # 用 printable 高的那个 pbase（--force-pbase 可强制）
    if "--force-pbase" in argv:
        fp = int(argv[argv.index("--force-pbase") + 1])
        cand = [(0, fp, xor_decode(seg[:min(n, 4096)], key4096, fp))]
    else:
        cand = []
        for pbase in (base, 0):
            out = xor_decode(seg[:min(n, 4096)], key4096, pbase)
            printable = sum(1 for c in out if 32 <= c < 127 or c in (9, 10, 13))
            cand.append((printable, pbase, out))
        cand.sort(reverse=True)
    printable, pbase, head = cand[0]
    print("chosen pbase=%d printable=%d" % (pbase, printable))
    print("content_head256=%s" % head[:256].hex(" "))
    print("as u32 LE @0..32: %s" % [le32(head, i) for i in range(0, 32, 4)])
    print("as u32 BE @0..32: %s" % [be32(head, i) for i in range(0, 32, 4)])

    runs = [(m.start(), m.group()) for m in re.finditer(rb"[\x20-\x7e]{%d,}" % minstr, head)]
    print("runs(>=%d)=%d" % (minstr, len(runs)))
    for at, s in runs[:40]:
        print("  @%-8d %r" % (at, s[:100]))

    if out_path:
        full = xor_decode(data[base:], key4096, base)
        with open(out_path, "wb") as f:
            f.write(full)
        print("WROTE %s (%d B)" % (out_path, len(full)))

    if "--tail" in argv:
        tn = int(argv[argv.index("--tail") + 1])
        seg2 = data[-tn:] if tn < len(data) - base else data[base:]
        tbase = len(data) - tn if tn < len(data) - base else base
        out2 = xor_decode(seg2[:min(tn, 1 << 20)], key4096, tbase)
        pr = sum(1 for c in out2 if 32 <= c < 127 or c in (9, 10, 13))
        try:
            d2 = out2.decode("utf-8", errors="replace")
            bad2 = d2.count("�")
        except Exception:
            bad2 = 9999
        print("TAIL tn=%d offset=%d printable=%d/%d utf8_bad=%d"
              % (tn, len(data) - tn, pr, len(out2), bad2))
        print("tail_head64=%s" % out2[:64].hex(" "))
        import re as _re
        runs2 = [(m.start(), m.group()) for m in _re.finditer(rb"[\x20-\x7e]{6,}", out2)]
        print("tail_runs=%d" % len(runs2))
        for at, s in runs2[:30]:
            print("  @%-8d %r" % (at, s[:100]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
