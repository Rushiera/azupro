# -*- coding: utf-8 -*-
"""读 Local\\Rocket.ModKeys.v2 共享映射的内容，判它是不是「游戏侧键表」。

判据：
  - 含 mod 名/键名（如 $show_outer / 寒悠悠 / APMI_World_…）→ d3d11.dll 确实在游戏进程里，
    问题落在 ini include / target 这一层；
  - 只有二进制垃圾/空 → 是 Rocket 管理器自己建的缓存，游戏侧未连上。
"""
import ctypes
import ctypes.wintypes as wt
import sys

k32 = ctypes.windll.kernel32
k32.OpenFileMappingW.restype = wt.HANDLE
k32.OpenFileMappingW.argtypes = [wt.DWORD, wt.BOOL, wt.LPCWSTR]
k32.MapViewOfFile.restype = ctypes.c_void_p
k32.MapViewOfFile.argtypes = [wt.HANDLE, wt.DWORD, wt.DWORD, wt.DWORD, ctypes.c_size_t]

NAME = r"Local\Rocket.ModKeys.v2"
FILE_MAP_READ = 0x0004


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    h = k32.OpenFileMappingW(FILE_MAP_READ, False, NAME)
    if not h:
        print("ABSENT|%s  err=%d" % (NAME, ctypes.get_last_error()))
        return 1
    size = ctypes.c_ulonglong(0)
    k32.GetFileSizeEx(h, ctypes.byref(size))
    print("MAP|%s size=%d" % (NAME, size.value))
    take = min(size.value or 4096, 8192)
    p = k32.MapViewOfFile(h, FILE_MAP_READ, 0, 0, take)
    if not p:
        print("MAPVIEW_FAILED err=%d" % ctypes.get_last_error())
        return 2
    raw = ctypes.string_at(p, take)
    k32.UnmapViewOfFile(ctypes.c_void_p(p))
    k32.CloseHandle(h)
    nz = sum(1 for b in raw if b)
    print("DUMP|len=%d nonzero=%d" % (take, nz))
    txt = "".join(chr(b) if 32 <= b < 127 else "." for b in raw[:512])
    print("ASCII|%s" % txt)
    # UTF-16 视角
    try:
        u = raw[:512].decode("utf-16le", "ignore")
        print("U16  |%s" % "".join(c if 32 <= ord(c) < 0x2E80 or ord(c) > 0x3000 else "." for c in u))
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
