# -*- coding: utf-8 -*-
"""命名对象探测：判 3DMigoto / Rocket IPC 在不在（= d3d11.dll 是否真的进了游戏进程）。

零权限判据（同 session、同用户，默认 DACL 允许打开映射）：
  Local\\Rocket.ModKeys.v2.Writer  ← Rocket 与改造版 3DMigoto 的键状态通道
  Local\\3DMigoto*                 ← 3DMigoto 自身的命名对象
"""
import ctypes
import ctypes.wintypes as wt
import sys

k32 = ctypes.windll.kernel32
k32.OpenFileMappingW.restype = wt.HANDLE
k32.OpenFileMappingW.argtypes = [wt.DWORD, wt.BOOL, wt.LPCWSTR]
k32.OpenEventW.restype = wt.HANDLE
k32.OpenEventW.argtypes = [wt.DWORD, wt.BOOL, wt.LPCWSTR]

FILE_MAP_READ = 0x0004
EVENT_MODIFY_STATE = 0x0002
SYNCHRONIZE = 0x00100000

CANDS_MAP = [
    r"Local\Rocket.ModKeys.v2.Writer",
    r"Local\Rocket.ModKeys.v2.Reader",
    r"Local\Rocket.ModKeys.v2",
    r"Local\3DMigoto.DLL",
    r"Local\3DMigotoReloadConfig",
]
CANDS_EVENT = [
    r"Local\Rocket.ModKeys.v2.Event",
    r"Local\3DMigotoReloadConfig",
    r"Local\Rocket.EndfieldRuntime.Event",
]


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    for name in CANDS_MAP:
        h = k32.OpenFileMappingW(FILE_MAP_READ, False, name)
        print("MAP  |%-34s %s%s" % (name, "EXISTS" if h else "absent",
                                    (" err=%d" % ctypes.get_last_error()) if not h else ""))
        if h:
            k32.CloseHandle(h)
    for name in CANDS_EVENT:
        h = k32.OpenEventW(SYNCHRONIZE | EVENT_MODIFY_STATE, False, name)
        print("EVENT|%-34s %s%s" % (name, "EXISTS" if h else "absent",
                                    (" err=%d" % ctypes.get_last_error()) if not h else ""))
        if h:
            k32.CloseHandle(h)
    return 0


if __name__ == "__main__":
    sys.exit(main())
