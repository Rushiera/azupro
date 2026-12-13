# -*- coding: utf-8 -*-
"""进程完整性级别 / 提权态探针：判「Rocket 有没有权限注入 high 的游戏」。

用法：proc_ilvl.py <pid> [pid...]
输出：IL（Low/Medium/High/System）+ elevation（管理员令牌是否已提升）
判据：Rocket 若是 Medium + elevation=0 → 对 High 的游戏 OpenProcess 会被拒，注入必失败。
"""
import ctypes
import ctypes.wintypes as wt
import sys

k32 = ctypes.windll.kernel32
adv = ctypes.windll.advapi32

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TOKEN_QUERY = 0x0008
TokenIntegrityLevel = 25
TokenElevation = 20


class SID_AND_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("Sid", ctypes.c_void_p), ("Attributes", wt.DWORD)]


class TOKEN_MANDATORY_LABEL(ctypes.Structure):
    _fields_ = [("Label", SID_AND_ATTRIBUTES)]


class TOKEN_ELEVATION(ctypes.Structure):
    _fields_ = [("TokenIsElevated", wt.DWORD)]


def il_of(pid):
    h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h:
        return "OPEN_FAILED(err=%d)" % ctypes.get_last_error(), None
    tok = wt.HANDLE()
    if not adv.OpenProcessToken(h, TOKEN_QUERY, ctypes.byref(tok)):
        k32.CloseHandle(h)
        return "TOKEN_FAILED(err=%d)" % ctypes.get_last_error(), None
    size = wt.DWORD(0)
    adv.GetTokenInformation(tok, TokenIntegrityLevel, None, 0, ctypes.byref(size))
    buf = ctypes.create_string_buffer(size.value)
    level = "?"
    if adv.GetTokenInformation(tok, TokenIntegrityLevel, buf, size, ctypes.byref(size)):
        tml = ctypes.cast(buf, ctypes.POINTER(TOKEN_MANDATORY_LABEL)).contents
        sid_ptr = ctypes.c_void_p(tml.Label.Sid)
        adv.GetSidSubAuthorityCount.restype = ctypes.POINTER(ctypes.c_ubyte)
        adv.GetSidSubAuthorityCount.argtypes = [ctypes.c_void_p]
        adv.GetSidSubAuthority.restype = ctypes.POINTER(wt.DWORD)
        adv.GetSidSubAuthority.argtypes = [ctypes.c_void_p, wt.DWORD]
        cnt = adv.GetSidSubAuthorityCount(sid_ptr).contents.value
        rid = adv.GetSidSubAuthority(sid_ptr, cnt - 1)
        val = rid.contents.value
        level = {0x1000: "Low(0x1000)", 0x2000: "Medium(0x2000)",
                 0x3000: "High(0x3000)", 0x4000: "System(0x4000)"}.get(val, hex(val))
    elev = wt.DWORD(0)
    e = TOKEN_ELEVATION()
    esz = wt.DWORD(ctypes.sizeof(e))
    elev_ok = adv.GetTokenInformation(tok, TokenElevation, ctypes.byref(e), esz, ctypes.byref(esz))
    k32.CloseHandle(tok)
    k32.CloseHandle(h)
    return level, (e.TokenIsElevated if elev_ok else None)


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    for a in argv:
        pid = int(a, 0)
        lvl, elev = il_of(pid)
        print("PID|%d|IL=%s|elevated=%s" % (pid, lvl, elev))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
