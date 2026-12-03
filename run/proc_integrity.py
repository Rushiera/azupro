# -*- coding: utf-8 -*-
"""只读探针：比较游戏进程与本进程的完整性级别（判断 SendInput 是否被 UIPI 挡）。"""
import ctypes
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


target = 21120
me = k32.GetCurrentProcessId()
names = {0x1000: "LOW", 0x2000: "MEDIUM", 0x3000: "HIGH", 0x4000: "SYSTEM"}
for pid, label in [(target, "game"), (me, "self")]:
    v, err = integrity(pid)
    print("%s pid=%d integrity=%s(0x%X) err=%d" % (label, pid, names.get(v, "?"), v or 0, err))
