# -*- coding: utf-8 -*-
"""扫描进程内存，找 8 字节小端值（如对象 klass 指针）的全部命中。

用法：py-run find_instance.py <pid> <hex_value>
输出：JSON {pid, value, hits: [{addr, next8}]}  —— addr 是命中位置（若为对象头，+0 = klass）
判据：对象头命中时 +8 是 monitor（未加锁通常为 0）；字段/栈命中则五花八门。
"""
import ctypes
import ctypes.wintypes as wt
import json
import struct
import sys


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
READABLE = {0x02, 0x04, 0x20, 0x40, 0x80}

pid = int(sys.argv[1])
target = int(sys.argv[2], 16)
pat = struct.pack("<Q", target)

h = k32.OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION, False, pid)
if not h:
    print(json.dumps({"ok": False, "error": "open_process", "err": ctypes.get_last_error()}))
    raise SystemExit(1)

CHUNK = 4 << 20
buf = ctypes.create_string_buffer(CHUNK)
nread = ctypes.c_size_t(0)
hits = []
addr = 0
mbi = MBI64()
total_read = 0
while k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)):
    base = mbi.BaseAddress
    size = mbi.RegionSize
    if mbi.State == MEM_COMMIT and mbi.Protect in READABLE and size > 0:
        off = 0
        while off < size:
            to_read = min(CHUNK, size - off)
            ok = k32.ReadProcessMemory(h, ctypes.c_void_p(base + off), buf, to_read, ctypes.byref(nread))
            if ok and nread.value:
                data = buf.raw[: nread.value]
                total_read += nread.value
                start = 0
                while True:
                    i = data.find(pat, start)
                    if i < 0:
                        break
                    hits.append(base + off + i)
                    start = i + 1
            off += to_read
    addr = base + size
    if addr == 0:
        break
k32.CloseHandle(h)

out = []
for a in hits[:400]:
    n8 = struct.unpack("<Q", (lambda b: b if len(b) == 8 else b + b"\x00" * (8 - len(b)))(
        ctypes.string_at(a + 8, 8))) if False else None
    # 读 +8（monitor）与 +16 两个 8 字节做候选过滤
    raw = ctypes.create_string_buffer(24)
    ok = k32.ReadProcessMemory(k32.OpenProcess(PROCESS_VM_READ, False, pid), ctypes.c_void_p(a + 8), raw, 16, ctypes.byref(nread)) if False else None
    out.append(a)

# 简化：直接再开一次句柄做候选过滤
h2 = k32.OpenProcess(PROCESS_VM_READ, False, pid)
rows = []
for a in hits[:400]:
    raw = ctypes.create_string_buffer(24)
    n = ctypes.c_size_t(0)
    ok = k32.ReadProcessMemory(h2, ctypes.c_void_p(a), raw, 24, ctypes.byref(n))
    if ok and n.value >= 24:
        b = raw.raw[:24]
        klass = struct.unpack("<Q", b[0:8])[0]
        monitor = struct.unpack("<Q", b[8:16])[0]
        f16 = struct.unpack("<Q", b[16:24])[0]
        if klass == target:
            rows.append({"addr": hex(a), "monitor": monitor, "f16": hex(f16)})
k32.CloseHandle(h2)

print(json.dumps({"ok": True, "pid": pid, "value": hex(target), "total_read": total_read,
                  "hits": len(hits), "candidates": rows}, ensure_ascii=False, indent=1))
