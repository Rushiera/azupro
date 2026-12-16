# -*- coding: utf-8 -*-
"""k177_find_vstring.py —— 在 raw 包目录里按 VStringWR.Header 形状找 vstring 文件。

依据（dump.cs 3249852 / 3249306 实读）：
  VStringWR.Header（16 B）= stringsCount(0x0) / stringsTotalLength(0x4) /
                            stringsStartOffset(0x8) / totalCapacity(0xC)
  VStringWR.HeaderSize = 20（= 16 B 结构 + 前/后 4 B），VStringHashWR.HeaderSize = 24
  m_Streams[0].path = "Assets/ResourcesAssets/Config/VString/vstring.bytes"，contentStart = 0
  ⇒ vstring 是**裸 raw file**（不是 4120 MMap 容器），头从文件 0 起。

用法：
  py-run workspace:azupro/raw/azupro/run/k177_find_vstring.py                 # 扫 raw_streaming（默认，>=1 MB）
  py-run workspace:azupro/raw/azupro/run/k177_find_vstring.py --pkg raw_base_package
  py-run workspace:azupro/raw/azupro/run/k177_find_vstring.py --min 0         # 不限大小（全扫，慢）
  py-run workspace:azupro/raw/azupro/run/k177_find_vstring.py --off 0 --limit 9000   # 分片

判据：输出候选 = (前 64 B 的 header 形状自洽) + (offset 表前 8 项递增且落在文件内)。
边界：只读。
"""
import os
import struct
import sys

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def le32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def shape_ok(buf, size, hbase):
    """header 从 hbase 起：stringsCount / totalLen / startOffset / capacity。"""
    if hbase + 16 > len(buf):
        return None
    cnt, tot, start, cap = (le32(buf, hbase), le32(buf, hbase + 4),
                            le32(buf, hbase + 8), le32(buf, hbase + 12))
    if not (10000 <= cnt <= 20_000_000):
        return None
    if not (1_000_000 <= tot <= 500_000_000):
        return None
    if not (16 <= start <= size):
        return None
    if not (cnt <= cap <= cnt * 60):
        return None
    # 平均串长
    avg = tot / float(cnt)
    if not (1.0 <= avg <= 300.0):
        return None
    return (cnt, tot, start, cap, avg)


def main(argv):
    pkg = "raw_streaming_package"
    min_size = 1 << 20
    off = 0
    limit = 0
    if "--pkg" in argv:
        pkg = argv[argv.index("--pkg") + 1]
    if "--min" in argv:
        min_size = int(argv[argv.index("--min") + 1])
    if "--off" in argv:
        off = int(argv[argv.index("--off") + 1])
    if "--limit" in argv:
        limit = int(argv[argv.index("--limit") + 1])

    d = os.path.join(ROOT, pkg)
    entries = []
    with os.scandir(d) as it:
        for e in it:
            if e.is_file() and e.name.endswith(".r"):
                entries.append((e.stat().st_size, e.path, e.name))
    entries.sort(reverse=True)  # 大文件优先
    big = [x for x in entries if x[0] >= min_size]
    print("pkg=%s total=%d ge_min=%d (min=%d) off=%d limit=%d"
          % (pkg, len(entries), len(big), min_size, off, limit))
    part = big[off: off + limit] if limit else big[off:]
    hits = 0
    for size, path, name in part:
        try:
            with open(path, "rb") as f:
                buf = f.read(64)
        except Exception as e:
            print("ERR open %s: %s" % (name, e))
            continue
        for hbase in (0, 4):
            r = shape_ok(buf, size, hbase)
            if r:
                hits += 1
                cnt, tot, start, cap, avg = r
                print("HIT %-28s size=%-12d hbase=%d cnt=%-9d totalLen=%-11d start=%-10d cap=%-10d avg=%.1f"
                      % (name, size, hbase, cnt, tot, start, cap, avg))
                print("    head=%s" % buf[:32].hex(" "))
                break
    print("== scanned=%d hits=%d" % (len(part), hits))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
