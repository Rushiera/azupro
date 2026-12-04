# -*- coding: utf-8 -*-
"""YooAsset 包清单（`*_package_*.bytes`）探针：确认它是明文清单 + 找表资源所在的 bundle。

用法：
  py-run k110_manifest_probe.py hex                 # 看 default_package 头 160 字节
  py-run k110_manifest_probe.py find Config/Table   # 在全量 manifest 里搜字符串并打印上下文偏移
"""
import glob
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\default_package"
MAN = os.path.join(BASE, "0release_default_package_3075915.bytes")


def load():
    with open(MAN, "rb") as f:
        return f.read()


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "hex"
    data = load()
    print("size=%d" % len(data), flush=True)
    if mode == "hex":
        print(data[:160].hex(" "), flush=True)
        # 尝试 u16 长度前缀字符串序列
        print("\n-- u16-len string scan (first 400 bytes) --", flush=True)
        off = 0
        for _ in range(40):
            if off + 2 > 400:
                break
            ln = int.from_bytes(data[off:off + 2], "little")
            if 0 < ln <= 120 and off + 2 + ln <= len(data):
                s = data[off + 2:off + 2 + ln]
                if all(32 <= c < 127 for c in s):
                    print("  @%d len=%d %r" % (off, ln, s.decode()), flush=True)
                    off += 2 + ln
                    continue
            print("  @%d int32/u32=%d  (bytes %s)" % (off, int.from_bytes(data[off:off + 4], "little"), data[off:off + 8].hex()), flush=True)
            off += 4
    elif mode == "find":
        kw = sys.argv[2].encode() if len(sys.argv) > 2 else b"Config/Table"
        print("kw=%r" % kw, flush=True)
        idx = 0
        n = 0
        while True:
            i = data.find(kw, idx)
            if i < 0:
                break
            n += 1
            if n <= 20:
                s = data[max(0, i - 60):i + 120]
                pr = "".join(chr(c) if 32 <= c < 127 else "." for c in s)
                print("  @%d |%s|" % (i, pr), flush=True)
            idx = i + 1
        print("hits=%d" % n, flush=True)
        # 统计清单里出现的字符串（u16 长度前缀 + 可打印）
        cnt = 0
        offs = []
        for m in re.finditer(rb"[\x20-\x7e]{6,}", data):
            cnt += 1
            if cnt <= 5:
                offs.append((m.start(), m.group()[:60]))
        print("printable_runs(>=6)=%d  sample=%s" % (cnt, offs), flush=True)


if __name__ == "__main__":
    main()
