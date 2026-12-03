# -*- coding: utf-8 -*-
"""静态导入表取证：列出 PE 的 import / delay-import DLL，并标注该 DLL 是否
   ① 在游戏根 ② 在 _Data/Plugins/x86_64 ③ 在 System32 ④ 全无（= 可新增代理的候选）。

用法：python pe_imports.py <pe 绝对路径> [...]
"""
import json
import os
import struct
import sys

GAME_ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
PLUGINS = os.path.join(GAME_ROOT, "AzurPromiliaJP_Data", "Plugins", "x86_64")
SYS32 = r"C:\Windows\System32"


def rva_to_off(rva, sections, size_of_headers):
    for va, vsz, raw_off, raw_sz in sections:
        if va <= rva < va + max(vsz, raw_sz):
            return raw_off + (rva - va)
    if rva < size_of_headers:
        return rva
    return None


def read_cstr(b, off):
    if off is None or off >= len(b):
        return None
    end = b.find(b"\x00", off)
    if end < 0:
        end = len(b)
    try:
        return b[off:end].decode("latin-1")
    except Exception:
        return None


def parse(path):
    with open(path, "rb") as f:
        b = f.read()
    if b[:2] != b"MZ":
        return {"path": path, "error": "not PE"}
    pe_off = struct.unpack_from("<I", b, 0x3C)[0]
    if b[pe_off:pe_off + 4] != b"PE\x00\x00":
        return {"path": path, "error": "no PE sig"}
    coff = pe_off + 4
    nsec, = struct.unpack_from("<H", b, coff + 2)
    opt_size, = struct.unpack_from("<H", b, coff + 16)
    opt_off = coff + 20
    magic, = struct.unpack_from("<H", b, opt_off)
    pe32p = magic == 0x20B
    dd_off = opt_off + (112 if pe32p else 96)
    size_of_headers = struct.unpack_from("<I", b, opt_off + 60)[0]
    n_dd = struct.unpack_from("<I", b, dd_off - 4)[0]
    dirs = []
    for i in range(min(n_dd, 16)):
        rva, sz = struct.unpack_from("<II", b, dd_off + i * 8)
        dirs.append((rva, sz))
    sec_off = opt_off + opt_size
    sections = []
    for i in range(nsec):
        o = sec_off + i * 40
        name = b[o:o + 8].rstrip(b"\x00").decode("latin-1", "replace")
        vsz, va, raw_sz, raw_off = struct.unpack_from("<IIII", b, o + 8)
        sections.append((va, vsz, raw_off, raw_sz, name))

    def collect(idx):
        out = []
        if idx >= len(dirs):
            return out
        rva, sz = dirs[idx]
        if not rva:
            return out
        off = rva_to_off(rva, [(s[0], s[1], s[2], s[3]) for s in sections], size_of_headers)
        if off is None:
            return out
        i = 0
        while True:
            o = off + i * 20
            if o + 20 > len(b):
                break
            oft, ts, fc, name_rva, ft = struct.unpack_from("<IIIII", b, o)
            if not (oft or name_rva or ft):
                break
            n_off = rva_to_off(name_rva, [(s[0], s[1], s[2], s[3]) for s in sections], size_of_headers)
            name = read_cstr(b, n_off)
            # 数导入函数个数
            cnt = 0
            thunk_off = rva_to_off(oft or ft, [(s[0], s[1], s[2], s[3]) for s in sections], size_of_headers)
            if thunk_off:
                step = 8 if pe32p else 4
                fmt = "<Q" if pe32p else "<I"
                while thunk_off + step <= len(b):
                    v, = struct.unpack_from(fmt, b, thunk_off)
                    if v == 0:
                        break
                    cnt += 1
                    thunk_off += step
                    if cnt > 5000:
                        break
            out.append({"dll": name, "funcs": cnt})
            i += 1
        return out

    imports = collect(1)
    delays = collect(13)

    def where(name):
        if not name:
            return "?"
        low = name.lower()
        locs = []
        if os.path.exists(os.path.join(GAME_ROOT, low)):
            locs.append("game_root")
        if os.path.exists(os.path.join(PLUGINS, low)):
            locs.append("plugins")
        if os.path.exists(os.path.join(SYS32, low)):
            locs.append("system32")
        # api-set / apisetschema 走虚拟目录，system32 下不一定有同名文件
        return locs or ["absent"]

    for row in imports + delays:
        row["where"] = where(row["dll"])

    return {
        "path": path,
        "size": len(b),
        "machine_pe32plus": pe32p,
        "sections": [{"name": s[4], "va": hex(s[0]), "vsz": s[1], "raw_sz": s[3]} for s in sections],
        "imports": imports,
        "delay_imports": delays,
    }


def main():
    targets = sys.argv[1:]
    out = [parse(t) for t in targets]
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
