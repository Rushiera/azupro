# -*- coding: utf-8 -*-
"""运行时内存扫描：找 SDK 登录相关字符串（get-auth / user/login 的字段结构）"""
import ctypes, ctypes.wintypes as wt, json, time

class MBI64(ctypes.Structure):
    _fields_ = [
        ("BaseAddress", ctypes.c_ulonglong),
        ("AllocationBase", ctypes.c_ulonglong),
        ("AllocationProtect", wt.DWORD),
        ("__a1", wt.DWORD),
        ("RegionSize", ctypes.c_ulonglong),
        ("State", wt.DWORD),
        ("Protect", wt.DWORD),
        ("Type", wt.DWORD),
        ("__a2", wt.DWORD),
    ]

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.OpenProcess.restype = wt.HANDLE
k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
k32.VirtualQueryEx.restype = ctypes.c_size_t
k32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.POINTER(MBI64), ctypes.c_size_t]
k32.ReadProcessMemory.restype = wt.BOOL
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
k32.CloseHandle.argtypes = [wt.HANDLE]

PROCESS_VM_READ = 0x0010
PROCESS_QUERY_INFORMATION = 0x0400
MEM_COMMIT = 0x1000
READABLE = {0x02, 0x04, 0x20, 0x40, 0x80}  # RO / RW / EXEC_RO / EXEC_RW / WRITECOPY

PID = 19020
PATS = [b"get-auth", b"user/login", b"send-code", b"R_CODE", b"CheckAccount", b"LOGIN_UID"]

h = k32.OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION, False, PID)
print("handle", h, "err", ctypes.get_last_error())
if not h:
    raise SystemExit(1)

CHUNK = 4 << 20
found = []
t0 = time.time()
addr = 0
scanned = 0
while addr < 0x7FFFFFFFFFFF and time.time() - t0 < 100:
    mbi = MBI64()
    r = k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi))
    if not r:
        break
    base = mbi.BaseAddress
    size = mbi.RegionSize
    if mbi.State == MEM_COMMIT and (mbi.Protect & 0xFF) in READABLE:
        off = 0
        while off < size and time.time() - t0 < 100:
            n = min(CHUNK, size - off)
            buf = ctypes.create_string_buffer(n)
            got = ctypes.c_size_t()
            if k32.ReadProcessMemory(h, ctypes.c_void_p(base + off), buf, n, ctypes.byref(got)):
                data = buf.raw[:got.value]
                scanned += len(data)
                for pat in PATS:
                    i = data.find(pat)
                    while i >= 0:
                        ctx = data[max(0, i - 300):i + 500]
                        found.append({"pat": pat.decode(), "addr": base + off + i, "ctx": ctx})
                        i = data.find(pat, i + 1)
                        if len(found) >= 200:
                            break
            off += n
    addr = base + size

k32.CloseHandle(h)
print("scanned MB", round(scanned / 1048576, 1), "found", len(found), "elapsed", round(time.time() - t0, 1))

out = []
for f in found[:60]:
    ctx = f["ctx"]
    txt = "".join(chr(c) if 32 <= c < 127 else "." for c in ctx)
    # UTF-16 尝试
    try:
        u16 = ctx.decode("utf-16-le", "ignore")
        u16 = "".join(ch if 32 <= ord(ch) < 127 or ch in "\n" else "." for ch in u16)
    except Exception:
        u16 = ""
    out.append({"pat": f["pat"], "addr": f["addr"], "txt": txt[:700], "u16": u16[:700]})

json.dump(out, open(r"D:\Mau\WorkSpace\azupro\raw\azupro\run\mem_scan.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for o in out[:25]:
    print("=" * 10, o["pat"], hex(o["addr"]))
    print("TXT:", o["txt"][:500])
    if o["u16"]:
        print("U16:", o["u16"][:500])
