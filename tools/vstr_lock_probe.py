"""vstring 容器独占打开探针——起游戏前判定「文件有没有被别人持有」。

判据：CreateFileW(dwShareMode=0) 成功 = 无任何其他句柄持有 → mmap 不该报 error 32。
      失败 = 有进程持有（拿 GetLastError 区分 ERROR_SHARING_VIOLATION=32 / 其它）。

用法：py-run workspace:azupro/raw/azupro/tools/vstr_lock_probe.py <容器绝对路径>
"""
import ctypes
import os
import sys

GENERIC_READ = 0x80000000
OPEN_EXISTING = 3
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.CreateFileW.restype = ctypes.c_void_p
k32.CreateFileW.argtypes = [
    ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
    ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
]


def probe(path):
    h = k32.CreateFileW(path, GENERIC_READ, 0, None, OPEN_EXISTING, 0, None)
    if h == INVALID_HANDLE_VALUE:
        err = ctypes.get_last_error()
        return False, err
    k32.CloseHandle(ctypes.c_void_p(h))
    return True, 0


def main():
    if len(sys.argv) < 2:
        print("ERR|NEED_PATH|用法 vstr_lock_probe.py <绝对路径>")
        return 2
    path = sys.argv[1]
    if not os.path.exists(path):
        print(f"ERR|NOT_FOUND|{path}")
        return 2
    size = os.path.getsize(path)
    ok, err = probe(path)
    if ok:
        print(f"FREE|exclusive-open=ok|size={size}|{path}")
        return 0
    name = {32: "ERROR_SHARING_VIOLATION", 5: "ERROR_ACCESS_DENIED"}.get(err, "UNKNOWN")
    print(f"LOCKED|exclusive-open=fail|err={err}({name})|size={size}|{path}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
