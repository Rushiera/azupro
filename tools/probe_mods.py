"""列进程模块，按「是否非系统目录」分流，并对每个模块做 d3d9 导入/延迟导入探测。

用法：
  python probe_mods.py <pid>            # 列出模块：第三方路径 + 含 d3d9 的模块 + 按序数导入的模块
判据：第三方模块 = 不在 C:\Windows 下；可疑 = 模块导入表中出现 d3d9.dll 或 delay-import 中出现。
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import struct
import sys

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
LIST_MODULES_ALL = 0x03


def enum_modules(pid):
    psapi = ctypes.WinDLL("psapi.dll")
    k32 = ctypes.WinDLL("kernel32.dll", use_last_error=True)
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        raise OSError(f"OpenProcess failed err={ctypes.get_last_error()}")
    arr = (wt.HMODULE * 4096)()
    needed = wt.DWORD(0)
    ok = psapi.EnumProcessModulesEx(h, ctypes.byref(arr), ctypes.sizeof(arr), ctypes.byref(needed), LIST_MODULES_ALL)
    if not ok:
        raise OSError(f"EnumProcessModulesEx failed err={ctypes.get_last_error()}")
    n = needed.value // ctypes.sizeof(wt.HMODULE)
    buf = ctypes.create_unicode_buffer(1024)
    out = []
    for i in range(n):
        psapi.GetModuleFileNameExW(h, arr[i], buf, 1024)
        out.append(buf.value)
    k32.CloseHandle(h)
    return out


def read_pe(path):
    with open(path, "rb") as f:
        data = f.read()
    if data[:2] != b"MZ":
        return None
    e = struct.unpack_from("<I", data, 0x3C)[0]
    if data[e:e + 4] != b"PE\0\0":
        return None
    coff = e + 4
    nsec = struct.unpack_from("<H", data, coff + 2)[0]
    optsz = struct.unpack_from("<H", data, coff + 16)[0]
    opt = coff + 20
    plus = struct.unpack_from("<H", data, opt)[0] == 0x20B
    dd_off = opt + (112 if plus else 96)
    ndd = struct.unpack_from("<I", data, dd_off - 4)[0]
    dirs = [struct.unpack_from("<II", data, dd_off + i * 8) for i in range(min(ndd, 16))]
    sects = []
    so = opt + optsz
    for i in range(nsec):
        s = so + i * 40
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, s + 8)
        sects.append((vaddr, vsize, rawptr, rawsize))
    return {"data": data, "dirs": dirs, "sects": sects, "plus": plus}


def rva2off(pe, rva):
    for vaddr, vsize, rawptr, rawsize in pe["sects"]:
        if vaddr <= rva < vaddr + max(vsize, rawsize):
            return rawptr + (rva - vaddr)
    return None


def cstr(pe, off, limit=256):
    d = pe["data"]
    end = d.find(b"\0", off, off + limit)
    return d[off:end if end >= 0 else off].decode("latin1", "replace")


def imports_of(path, want):
    pe = read_pe(path)
    if not pe:
        return []
    hits = []
    for which, idx in (("import", 1), ("delay", 13)):
        if len(pe["dirs"]) <= idx or pe["dirs"][idx][0] == 0:
            continue
        off = rva2off(pe, pe["dirs"][idx][0])
        if off is None:
            continue
        d = pe["data"]
        i = 0
        while True:  # import descriptors: 20B; delay: 32B
            if which == "import":
                o = off + i * 20
                oft, ts, fwd, namerva, ft = struct.unpack_from("<IIIII", d, o)
                step = 8 if pe["plus"] else 4
                thunk = oft or ft
                if namerva == 0:
                    break
                i += 1
            else:
                o = off + i * 32
                attrs, namerva, hmod, iat, intp, bound, unload, ts = struct.unpack_from("<IIIIIIII", d, o)
                if namerva == 0:
                    break
                step = 8 if pe["plus"] else 4
                thunk = intp
                i += 1
            no = rva2off(pe, namerva)
            if no is None:
                continue
            mod = cstr(pe, no).lower()
            if mod not in want:
                continue
            hits.append({"file": path, "kind": which, "module": mod})
    return hits


def main():
    pid = int(sys.argv[1])
    out_path = sys.argv[2] if len(sys.argv) > 2 else None
    lines = []

    def emit(s=""):
        print(s)
        lines.append(s)

    mods = enum_modules(pid)
    third = [m for m in mods if not m.lower().startswith(r"c:\windows")]
    emit(json.dumps({"pid": pid, "total": len(mods), "nonSystem": len(third)}, ensure_ascii=False))
    emit("--- ALL_MODULES ---")
    for m in mods:
        sz = os.path.getsize(m) if os.path.exists(m) else -1
        emit(f"{sz}\t{m}")
    emit("--- D3D9_REFS ---")
    for m in mods:
        try:
            for h in imports_of(m, {"d3d9.dll"}):
                emit(f"{h['kind']}\t{h['file']}")
        except Exception:
            pass
    if out_path:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))


if __name__ == "__main__":
    import traceback

    try:
        main()
    except Exception:
        out = sys.argv[2] if len(sys.argv) > 2 else None
        tb = traceback.format_exc()
        print(tb)
        if out:
            with open(out + ".err", "w", encoding="utf-8") as f:
                f.write(tb)
        sys.exit(1)
