# -*- coding: utf-8 -*-
"""按 il2cpp 类指针在目标进程私有可写内存里找对象实例（对象头首 8 字节 = Il2CppClass*）。

用法: python find_obj.py <pid> <klass_hex> [max_seconds=60] [limit=8]
输出: JSON 行 {"hits":[{"addr":"0x...","region":"0x...","head":"<64B hex>"}]}

为什么用外部进程扫: agent 的 peek 只能读单点，扫堆要遍历区段。
判据: 命中地址回填 agent getfield（obj=<addr>）能读出实例字段值。
"""
import ctypes
import ctypes.wintypes as wt
import json
import sys
import time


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
k32.ReadProcessMemory.argtypes = [
    wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)
]
k32.CloseHandle.argtypes = [wt.HANDLE]

PROCESS_VM_READ = 0x0010
PROCESS_QUERY_INFORMATION = 0x0400
MEM_COMMIT = 0x1000
MEM_PRIVATE = 0x20000
RW = {0x04, 0x08, 0x40, 0x80}  # RW / WRITECOPY / EXEC_RW / EXEC_WRITECOPY


def main() -> int:
    if len(sys.argv) < 3:
        print(json.dumps({"ok": False, "error": "usage: pid klass_hex [seconds] [limit]"}))
        return 2
    pid = int(sys.argv[1])
    target = int(sys.argv[2], 16)
    budget = float(sys.argv[3]) if len(sys.argv) > 3 else 60.0
    limit = int(sys.argv[4]) if len(sys.argv) > 4 else 8
    pat = target.to_bytes(8, "little")

    h = k32.OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION, False, pid)
    if not h:
        print(json.dumps({"ok": False, "error": "open_failed", "err": ctypes.get_last_error()}))
        return 1

    CHUNK = 4 << 20
    t0 = time.time()
    addr = 0
    scanned = 0
    hits = []
    while addr < 0x7FFFFFFFFFFF and time.time() - t0 < budget and len(hits) < limit:
        mbi = MBI64()
        if not k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)):
            break
        base = mbi.BaseAddress
        size = mbi.RegionSize
        use = mbi.State == MEM_COMMIT and (mbi.Protect & 0xFF) in RW and mbi.Type == MEM_PRIVATE
        if use and size <= (1 << 31):
            off = 0
            while off < size and time.time() - t0 < budget and len(hits) < limit:
                n = min(CHUNK, size - off)
                buf = ctypes.create_string_buffer(n)
                got = ctypes.c_size_t()
                if k32.ReadProcessMemory(h, ctypes.c_void_p(base + off), buf, n, ctypes.byref(got)):
                    data = buf.raw[: got.value]
                    scanned += len(data)
                    i = data.find(pat)
                    while i >= 0 and len(hits) < limit:
                        hits.append({
                            "addr": hex(base + off + i),
                            "region": hex(base),
                            "head": data[i: i + 64].hex(),
                        })
                        i = data.find(pat, i + 8)
                off += n
        addr = base + size
    k32.CloseHandle(h)
    print(json.dumps({
        "ok": True,
        "pid": pid,
        "klass": hex(target),
        "scanned_mb": round(scanned / 1048576.0, 1),
        "elapsed_s": round(time.time() - t0, 2),
        "hits": hits,
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
