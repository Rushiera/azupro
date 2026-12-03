"""用 Toolhelp32 快照列进程模块（不需要 VM_READ，先试低权限路径）。

用法：python probe_tlhelp.py <pid> [filter]
判据：能列出 = total 行；失败 = 打印 CreateToolhelp32Snapshot err。
"""
import ctypes
import ctypes.wintypes as wt
import sys

TH32CS_SNAPMODULE = 0x00000008
TH32CS_SNAPMODULE32 = 0x00000010
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


class MODULEENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD),
        ("th32ModuleID", wt.DWORD),
        ("th32ProcessID", wt.DWORD),
        ("GlblcntUsage", wt.DWORD),
        ("ProccntUsage", wt.DWORD),
        ("modBaseAddr", ctypes.c_void_p),
        ("modBaseSize", wt.DWORD),
        ("hModule", wt.HMODULE),
        ("szModule", wt.WCHAR * 256),
        ("szExePath", wt.WCHAR * 260),
    ]


def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    pid = int(sys.argv[1])
    filt = sys.argv[2].lower() if len(sys.argv) > 2 else ""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid)
    if not snap or snap == INVALID_HANDLE_VALUE:
        print(f"SNAP_FAIL err={ctypes.get_last_error()}")
        return
    me = MODULEENTRY32W()
    me.dwSize = ctypes.sizeof(MODULEENTRY32W)
    ok = k32.Module32FirstW(snap, ctypes.byref(me))
    n = 0
    rows = []
    while ok:
        n += 1
        p = me.szExePath
        if not filt or filt in p.lower() or filt in me.szModule.lower():
            rows.append((me.modBaseSize, p))
        ok = k32.Module32NextW(snap, ctypes.byref(me))
    k32.CloseHandle(snap)
    print(f"total={n}")
    for sz, p in sorted(rows):
        print(f"{sz}\t{p}")


if __name__ == "__main__":
    main()
