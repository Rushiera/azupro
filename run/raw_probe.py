# -*- coding: utf-8 -*-
"""探 raw_nostreaming / raw_base 的 .r 形态：是否 XOR 0x40 可解、解出是什么。

背景：
  - default_package 全量扫完（9,263 包）→ config 只有 story/timeline/behaviortree，**没有 TD 表**；
  - pathmap 顶层有 `Config/Table/NewTable/BaseData`，说明表数据存在于构建里；
  - `raw_nostreaming_package`（3,960 文件 / 24.7 MB，均值 6 KB）尺寸分布最像表/配置；
  - `FileStreamDecryption.ReadFileData/Text` 的伪代码是 `byte ^= 0x40`（§七 verified）⇒ 可能是「XOR 0x40 的原样文件」而非 UnityFS。

用法：py-run raw_probe.py [N]
判据：某包 XOR 0x40 前 64 B 变成可打印 ASCII（json/bytes）即命中该假设。
"""
import glob
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 8


def show(tag, b):
    """打一行十六进制 + 可打印预览。"""
    head = b[:48]
    hx = head.hex()
    txt = "".join(chr(c) if 32 <= c < 127 else "." for c in head)
    print("   %-8s %s | %s" % (tag, hx, txt), flush=True)


for pkg in ("raw_nostreaming_package", "raw_base_package", "static_package"):
    d = os.path.join(ROOT, pkg)
    files = sorted(glob.glob(os.path.join(d, "*.r")), key=os.path.getsize)
    print("\n== %s  n=%d ==" % (pkg, len(files)), flush=True)
    for p in files[:N]:
        raw = open(p, "rb").read()
        print(" %s  %d B" % (os.path.basename(p), len(raw)), flush=True)
        show("raw", raw)
        x = bytes(c ^ 0x40 for c in raw)
        show("xor40", x)
        # 也试「跳过 32 字节前缀」（FileOffsetEncryption 的形态）
        if len(raw) > 40:
            show("skip32", raw[32:])
            show("skip32x", bytes(c ^ 0x40 for c in raw[32:]))
