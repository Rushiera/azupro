# -*- coding: utf-8 -*-
"""Rocket.exe 进程名白名单原位改写：AzurPromilia.exe -> AzurPromiliaJP.exe。

判据：Rocket 的注入目标由硬编码 exe 名表决定（0x10b3e60 起一串：StarRail.exe /
ZenlessZoneZero.exe / YuanShen.exe / Endfield.exe / HTGame.exe / AzurPromilia.exe /
GenshinImpact.exe），另有 UTF-16 副本 @0x10c1948。日服客户端是 AzurPromiliaJP.exe，
不在表里 ⇒ 管理器永远认不到、也不会注入。

做法：只改这两处字符串的字节，容量固定（到下一条串的边界），文件大小不变。
  ASCII  @0x10b3ed8  容量 24 B（下一条 GenshinImpact.exe @0x10b3ef0）
  UTF-16 @0x10c1948  容量 40 B（下一条 launcher.exe     @0x10c1970）
备份：Rocket.exe.bak-azupro-20261214；回滚 = 拷回。
"""
import hashlib
import os
import shutil
import sys

EXE = r"D:\SteamLibrary\Game\YostarGames\Rocket 管理器\Rocket.exe"
BAK = EXE + ".bak-azupro-20261214"
SPOTS = (
    ("ascii", 0x10B3ED8, 24, b"AzurPromilia.exe", b"AzurPromiliaJP.exe"),
    ("utf16", 0x10C1948, 40, "AzurPromilia.exe".encode("utf-16le"),
     "AzurPromiliaJP.exe".encode("utf-16le")),
)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def main(apply=False):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    data = bytearray(open(EXE, "rb").read())
    print("exe=%s size=%d sha=%s" % (EXE, len(data), sha(EXE)))

    todo = []
    for name, off, cap, old, new in SPOTS:
        cur = bytes(data[off:off + len(old)])
        if bytes(data[off:off + len(new)]) == new:
            print("  %-6s ALREADY @%08x" % (name, off))
            continue
        if cur != old:
            print("  %-6s MISMATCH @%08x cur=%r" % (name, off, cur[:26]))
            return 3
        if len(new) + 2 > cap:
            print("  %-6s NO ROOM @%08x cap=%d need=%d" % (name, off, cap, len(new) + 2))
            return 4
        tail = bytes(data[off + len(old):off + cap])
        if any(tail):
            print("  %-6s TAIL NOT ZERO @%08x %r" % (name, off, tail))
            return 5
        todo.append((name, off, cap, new))
        print("  %-6s ok @%08x cap=%d -> %r" % (name, off, cap, new))

    if not todo:
        print("RESULT|already patched")
        return 0
    if not apply:
        print("DRY|would patch %d spot(s)" % len(todo))
        return 0

    if not os.path.exists(BAK):
        shutil.copy2(EXE, BAK)
        print("backup -> %s" % BAK)
    for name, off, cap, new in todo:
        data[off:off + cap] = new + b"\x00" * (cap - len(new))
    open(EXE, "wb").write(bytes(data))
    print("APPLIED|size=%d sha=%s" % (os.path.getsize(EXE), sha(EXE)))

    chk = open(EXE, "rb").read()
    ok = all(chk[off:off + len(new)] == new for _n, off, _c, _o, new in SPOTS)
    size_same = len(chk) == len(data)
    print("VERIFY|spots=%s size_same=%s" % (ok, size_same))
    return 0 if ok else 6


if __name__ == "__main__":
    sys.exit(main("--apply" in sys.argv[1:]))
