# -*- coding: utf-8 -*-
"""列目标进程模块（需同权限/提权）。用法：python list_modules.py <pid> [过滤子串]
结果写 D:\\Mau\\WorkSpace\\azupro\\raw\\azupro\\run\\mods_out.txt（不经 stdout，便于提权链路）。
"""
import ctypes
import sys
from ctypes import wintypes as wt

OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\mods_out.txt"
k32 = ctypes.windll.kernel32
psapi = ctypes.windll.psapi

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
LIST_MODULES_ALL = 0x03

k32.OpenProcess.restype = wt.HANDLE
psapi.EnumProcessModulesEx.argtypes = [
    wt.HANDLE, ctypes.POINTER(wt.HMODULE), wt.DWORD, ctypes.POINTER(wt.DWORD), wt.DWORD
]
psapi.GetModuleFileNameExW.argtypes = [wt.HANDLE, wt.HMODULE, wt.LPWSTR, wt.DWORD]


def main():
    pid = int(sys.argv[1])
    needle = sys.argv[2] if len(sys.argv) > 2 else ""
    out = []
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        out.append("OpenProcess failed err=%d" % ctypes.GetLastError())
        open(OUT, "w", encoding="utf-8").write("\n".join(out))
        return 1
    arr = (wt.HMODULE * 4096)()
    need = wt.DWORD(0)
    ok = psapi.EnumProcessModulesEx(h, arr, ctypes.sizeof(arr), ctypes.byref(need), LIST_MODULES_ALL)
    total = need.value // ctypes.sizeof(wt.HMODULE)
    out.append("pid=%d EnumModules ok=%s total=%d err=%d" % (pid, bool(ok), total, ctypes.GetLastError()))
    buf = ctypes.create_unicode_buffer(1024)
    need_guess = ("bcrypt", "version.dll", "bcrypt.dll")
    for i in range(min(total, 4096)):
        psapi.GetModuleFileNameExW(h, arr[i], buf, 1024)
        p = buf.value
        low = p.lower()
        if (needle and needle.lower() in low) or any(x in low for x in need_guess):
            out.append("   %s" % p)
    k32.CloseHandle(h)
    open(OUT, "w", encoding="utf-8").write("\n".join(out))
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
