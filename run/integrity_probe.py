# -*- coding: utf-8 -*-
"""只读探针：打印指定 pid 的完整性级别（或按进程名找 pid）。"""
import ctypes
import sys
from ctypes import wintypes as wt

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TOKEN_QUERY = 0x0008
TokenIntegrityLevel = 25

adv = ctypes.windll.advapi32
k32 = ctypes.windll.kernel32
adv.GetSidSubAuthorityCount.argtypes = [ctypes.c_void_p]
adv.GetSidSubAuthorityCount.restype = ctypes.POINTER(ctypes.c_ubyte)
adv.GetSidSubAuthority.argtypes = [ctypes.c_void_p, wt.DWORD]
adv.GetSidSubAuthority.restype = ctypes.POINTER(ctypes.c_ulong)

NAMES = {0x1000: "LOW", 0x2000: "MEDIUM", 0x3000: "HIGH", 0x4000: "SYSTEM"}


def integrity(pid):
    h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h:
        return None, ctypes.get_last_error()
    try:
        tok = wt.HANDLE()
        if not adv.OpenProcessToken(h, TOKEN_QUERY, ctypes.byref(tok)):
            return None, ctypes.get_last_error()
        try:
            size = wt.DWORD(0)
            adv.GetTokenInformation(tok, TokenIntegrityLevel, None, 0, ctypes.byref(size))
            buf = (ctypes.c_byte * size.value)()
            if not adv.GetTokenInformation(tok, TokenIntegrityLevel, buf, size, ctypes.byref(size)):
                return None, ctypes.get_last_error()
            sid_ptr = ctypes.cast(buf, ctypes.POINTER(ctypes.c_void_p))[0]
            n = adv.GetSidSubAuthorityCount(ctypes.c_void_p(sid_ptr))[0]
            last = adv.GetSidSubAuthority(ctypes.c_void_p(sid_ptr), n - 1)
            return last[0], 0
        finally:
            k32.CloseHandle(tok)
    finally:
        k32.CloseHandle(h)


def pids_by_name(name):
    import subprocess

    out = subprocess.run(
        ["tasklist", "/fo", "csv", "/nh"],
        capture_output=True,
        text=True,
        encoding="mbcs",
        errors="replace",
    ).stdout
    res = []
    for line in out.splitlines():
        parts = [x.strip('"') for x in line.split('","')]
        if len(parts) >= 2 and parts[0].lower() == name.lower():
            try:
                res.append(int(parts[1]))
            except ValueError:
                pass
    return res


def main():
    me = k32.GetCurrentProcessId()
    targets = []
    for a in sys.argv[1:]:
        if a.isdigit():
            targets.append((int(a), "pid"))
        else:
            for pid in pids_by_name(a):
                targets.append((pid, a))
    targets.append((me, "self"))
    for pid, label in targets:
        v, err = integrity(pid)
        print("%s pid=%d integrity=%s(0x%X) err=%d" % (label, pid, NAMES.get(v, "?"), v or 0, err))


if __name__ == "__main__":
    main()
