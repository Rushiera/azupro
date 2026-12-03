# -*- coding: utf-8 -*-
"""只读进程信息：路径 / 父进程 / 完整性 / 提权标志。"""
import ctypes
import sys
from ctypes import wintypes as wt

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TOKEN_QUERY = 0x0008
TokenIntegrityLevel = 25
TokenElevation = 20

ntdll = ctypes.windll.ntdll
k32 = ctypes.windll.kernel32
adv = ctypes.windll.advapi32

adv.GetSidSubAuthorityCount.argtypes = [ctypes.c_void_p]
adv.GetSidSubAuthorityCount.restype = ctypes.POINTER(ctypes.c_ubyte)
adv.GetSidSubAuthority.argtypes = [ctypes.c_void_p, wt.DWORD]
adv.GetSidSubAuthority.restype = ctypes.POINTER(ctypes.c_ulong)

NAMES = {0x1000: "LOW", 0x2000: "MEDIUM", 0x3000: "HIGH", 0x4000: "SYSTEM"}


class PROCESS_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("Reserved1", ctypes.c_void_p),
        ("PebBaseAddress", ctypes.c_void_p),
        ("Reserved2_0", ctypes.c_void_p),
        ("Reserved2_1", ctypes.c_void_p),
        ("UniqueProcessId", ctypes.c_void_p),
        ("InheritedFromUniqueProcessId", ctypes.c_void_p),
    ]


def proc_info(pid):
    h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h:
        return {"pid": pid, "err": ctypes.get_last_error()}
    info = {"pid": pid}
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wt.DWORD(1024)
        if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            info["path"] = buf.value
        else:
            info["path_err"] = ctypes.get_last_error()

        pbi = PROCESS_BASIC_INFORMATION()
        ret = ctypes.c_ulong(0)
        status = ntdll.NtQueryInformationProcess(
            h, 0, ctypes.byref(pbi), ctypes.sizeof(pbi), ctypes.byref(ret)
        )
        if status == 0:
            info["ppid"] = int(pbi.InheritedFromUniqueProcessId or 0)
        else:
            info["ppid_err"] = status

        tok = wt.HANDLE()
        if adv.OpenProcessToken(h, TOKEN_QUERY, ctypes.byref(tok)):
            try:
                d = wt.DWORD(0)
                got = wt.DWORD(0)
                if adv.GetTokenInformation(
                    tok, TokenElevation, ctypes.byref(d), ctypes.sizeof(d), ctypes.byref(got)
                ):
                    info["elevated"] = bool(d.value)
                size2 = wt.DWORD(0)
                adv.GetTokenInformation(tok, TokenIntegrityLevel, None, 0, ctypes.byref(size2))
                ibuf = (ctypes.c_byte * size2.value)()
                if adv.GetTokenInformation(
                    tok, TokenIntegrityLevel, ibuf, size2, ctypes.byref(size2)
                ):
                    sid_ptr = ctypes.cast(ibuf, ctypes.POINTER(ctypes.c_void_p))[0]
                    n = adv.GetSidSubAuthorityCount(ctypes.c_void_p(sid_ptr))[0]
                    last = adv.GetSidSubAuthority(ctypes.c_void_p(sid_ptr), n - 1)
                    info["integrity"] = NAMES.get(last[0], hex(last[0]))
            finally:
                k32.CloseHandle(tok)
        else:
            info["token_err"] = ctypes.get_last_error()
    finally:
        k32.CloseHandle(h)
    return info


def main():
    me = k32.GetCurrentProcessId()
    for a in sys.argv[1:]:
        try:
            pid = int(a)
        except ValueError:
            continue
        print(proc_info(pid))
    print(proc_info(me))


if __name__ == "__main__":
    main()
