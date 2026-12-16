# -*- coding: utf-8 -*-
"""PE 导入表：AzurPromiliaJP.exe / Base.dll / GameAssembly.dll"""
import struct, os, json

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\baseline"

def rva_to_off(sections, rva):
    for s in sections:
        if s["va"] <= rva < s["va"] + max(s["vsize"], s["rawsize"]):
            return s["rawptr"] + (rva - s["va"])
    return None

def imports(path):
    with open(path, "rb") as f:
        d = f.read()
    if d[:2] != b"MZ":
        return {"error": "not PE"}
    e = struct.unpack_from("<I", d, 0x3C)[0]
    nsec = struct.unpack_from("<H", d, e + 6)[0]
    opt_size = struct.unpack_from("<H", d, e + 20)[0]
    opt = e + 24
    magic = struct.unpack_from("<H", d, opt)[0]
    dd_off = opt + (112 if magic == 0x20b else 96)
    imp_rva, imp_size = struct.unpack_from("<II", d, dd_off + 8)  # import dir = entry 1
    secs = []
    st = opt + opt_size
    for i in range(nsec):
        o = st + i * 40
        secs.append({
            "name": d[o:o+8].rstrip(b"\x00").decode("latin-1", "replace"),
            "vsize": struct.unpack_from("<I", d, o+8)[0],
            "va": struct.unpack_from("<I", d, o+12)[0],
            "rawsize": struct.unpack_from("<I", d, o+16)[0],
            "rawptr": struct.unpack_from("<I", d, o+20)[0],
        })
    out = []
    if imp_rva:
        off = rva_to_off(secs, imp_rva)
        if off:
            while True:
                ent = d[off:off+20]
                if len(ent) < 20 or ent == b"\x00" * 20:
                    break
                name_rva = struct.unpack_from("<I", ent, 12)[0]
                if name_rva == 0:
                    break
                no = rva_to_off(secs, name_rva)
                if no is None:
                    break
                end = d.find(b"\x00", no)
                out.append(d[no:end].decode("latin-1", "replace"))
                off += 20
    return {"imports": out, "import_dir_rva": imp_rva, "sections": [s["name"] for s in secs]}

res = {}
for f in ["AzurPromiliaJP.exe", "AzurPromiliaJPBase.dll", "GameAssembly.dll"]:
    res[f] = imports(os.path.join(ROOT, f))
json.dump(res, open(os.path.join(OUT, "azupro_imports.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False, indent=1))
