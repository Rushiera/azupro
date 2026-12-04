# -*- coding: utf-8 -*-
"""k142_table_head：看「表数据流」那个 .r 的头与 contentStart 之后的内容（todo §九 #99 收口验证据）。

来源（2026-12-04 20:3x 运行时实锤）：
  `invoke TableMgr.get_mmapStream` → `ret=0x170f2dbe10` = `m_Streams[3]`
  该 stream 的 `<path>k__BackingField` = `…/AzurPromiliaJP_Data/.res/raw_streaming_package/BundleFiles/btcfsjbn698b2kvzuoww9w.r`
  其 `<contentStartPosition>` = 4120 ⇒ 正文从 4120 起。

用法：py-run k142_table_head.py [path] [start] [n]
判据：头部 64 B + 4120 起 64 B；能看出「非 UnityFS / 非文本」= 二进制表容器；并打印 4120 前 4112 B 里是否有可读串（头部描述）。
"""
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

DEFAULT = (r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\.res"
           r"\raw_streaming_package\BundleFiles\btcfsjbn698b2kvzuoww9w.r")
SRC = (r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
       r"\raw_streaming_package\btcfsjbn698b2kvzuoww9w.r")

p = sys.argv[1] if len(sys.argv) > 1 else DEFAULT
start = int(sys.argv[2]) if len(sys.argv) > 2 else 0
n = int(sys.argv[3]) if len(sys.argv) > 3 else 64

for tag, path in (("CACHE", p), ("SRC", SRC)):
    if not os.path.exists(path):
        print("%s 不存在: %s" % (tag, path))
        continue
    sz = os.path.getsize(path)
    print("==== %s  %s  %d B ====" % (tag, path, sz))
    with open(path, "rb") as fh:
        head = fh.read(64)
        print("  head64[%d] = %s" % (len(head), head.hex()))
        print("  head64 repr = %r" % (head,))
        fh.seek(4120)
        print("  @4120 hex = %s" % fh.read(64).hex())
        fh.seek(start)
        b = fh.read(n)
        print("  @%d hex = %s" % (start, b.hex()))

# 头部 0..4112 里的可打印 ASCII 串（表容器常带版本/名称）
if os.path.exists(DEFAULT):
    print("==== 缓存文件 0..4112 的可读串（len>=4） ====")
    with open(DEFAULT, "rb") as fh:
        blob = fh.read(4112)
    cur = bytearray()
    out = []
    for byte in blob:
        if 32 <= byte < 127:
            cur.append(byte)
        else:
            if len(cur) >= 4:
                out.append(cur.decode("ascii"))
            cur = bytearray()
    if len(cur) >= 4:
        out.append(cur.decode("ascii"))
    for s in out[:40]:
        print("  %r" % s)
    print("  total=%d" % len(out))
