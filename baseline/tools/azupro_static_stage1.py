# -*- coding: utf-8 -*-
"""接入面静态取证：IL2CPP metadata / PE 节区 / manifest / asar"""
import struct, re, json, os

ROOT = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\baseline"

url_re = re.compile(rb'(?:https?|wss?)://[A-Za-z0-9\-\._~:/?#\[\]@!$&()*+,;=%]{4,160}')
dom_re = re.compile(rb'\b[a-z][a-z0-9\-]{1,62}(?:\.[a-z0-9\-]{1,62}){1,5}\.(?:com|net|org|jp|cn|io|gg|co|tv|app|games|tech|dev|xyz|top|site|online|cloud|me|info|biz|cc|su|ru|kr|tw|hk|sg|uk|de|fr|eu|us|asia)\b')
TLD_BAD = {b'.dll', b'.exe', b'.json', b'.dat', b'.pak', b'.assets', b'.rs', b'.bytes', b'.txt',
           b'.png', b'.jpg', b'.wav', b'.bank', b'.bundle', b'.ress', b'.manifest', b'.meta',
           b'.xml', b'.log', b'.cfg', b'.ini', b'.sys', b'.bin', b'.so', b'.obj', b'.pdb'}
KEY = re.compile(rb'yostar|azur|promilia|manjuu|grpc|gateway|login|account|auth|passport|oauth|sdk|api', re.I)

res = {}

# 1) global-metadata.dat
mdp = os.path.join(ROOT, r"AzurPromiliaJP_Data\il2cpp_data\Metadata\global-metadata.dat")
with open(mdp, "rb") as f:
    head = f.read(16)
    f.seek(0)
    data = f.read()
res["metadata"] = {
    "size": len(data),
    "magic_le": hex(struct.unpack_from("<I", head, 0)[0]),
    "version": struct.unpack_from("<i", head, 4)[0],
}
urls = sorted({u.decode("latin-1") for u in url_re.findall(data)})
doms = set()
for m in dom_re.findall(data):
    s = m.decode("latin-1")
    if any(x in s for x in ("w3.org", "schemas.", "digicert", "sectigo")):
        continue
    if any(s.endswith(x) for x in (".dll", ".exe", ".json", ".png", ".jpg", ".dat")):
        continue
    doms.add(s)
key = sorted(d for d in doms if KEY.search(d.encode()))
res["metadata"]["urls"] = urls[:80]
res["metadata"]["url_count"] = len(urls)
res["metadata"]["key_domains"] = key[:150]
res["metadata"]["domain_count"] = len(doms)

# 2) PE 节区（GameAssembly / Base.dll / exe）
def pe_info(path):
    with open(path, "rb") as f:
        d = f.read(8192)
    if d[:2] != b"MZ":
        return {"error": "not PE"}
    e_lfanew = struct.unpack_from("<I", d, 0x3C)[0]
    if d[e_lfanew:e_lfanew + 4] != b"PE\0\0":
        return {"error": "no PE sig"}
    coff = e_lfanew + 4
    nsec = struct.unpack_from("<H", d, coff + 2)[0]
    opt_size = struct.unpack_from("<H", d, coff + 16)[0]
    opt = coff + 20
    magic = struct.unpack_from("<H", d, opt)[0]
    secs = []
    start = opt + opt_size
    for i in range(nsec):
        off = start + i * 40
        name = d[off:off + 8].rstrip(b"\x00").decode("latin-1", "replace")
        vsize = struct.unpack_from("<I", d, off + 8)[0]
        va = struct.unpack_from("<I", d, off + 12)[0]
        rawsize = struct.unpack_from("<I", d, off + 16)[0]
        rawptr = struct.unpack_from("<I", d, off + 20)[0]
        chars = struct.unpack_from("<I", d, off + 36)[0]
        secs.append({"name": name, "vsize": vsize, "va": va, "rawsize": rawsize,
                     "rawptr": rawptr, "exec": bool(chars & 0x20000000),
                     "ratio_rs_vs": round(rawsize / vsize, 3) if vsize else None})
    return {"magic": hex(magic), "sections": secs}

res["pe"] = {}
for f in ["AzurPromiliaJP.exe", "AzurPromiliaJPBase.dll", "GameAssembly.dll"]:
    res["pe"][f] = pe_info(os.path.join(ROOT, f))

# 3) manifest.json 头部
mp = os.path.join(ROOT, "manifest.json")
with open(mp, "rb") as f:
    mhead = f.read(2000)
res["manifest_head"] = mhead[:1200].decode("utf-8", "replace")

# 4) asar 解析
ap = os.path.join(ROOT, r"AZUPRO_JP_Gamelauncher\resources\app.asar")
asar = {"exists": os.path.exists(ap)}
if os.path.exists(ap):
    with open(ap, "rb") as f:
        sz1 = struct.unpack("<I", f.read(4))[0]
        sz2 = struct.unpack("<I", f.read(4))[0]
        hdr = f.read(sz2).decode("utf-8", "replace")
        base = 8 + sz2
        try:
            tree = json.loads(hdr)
        except Exception as e:
            tree = None
            asar["header_error"] = str(e)
        asar["header_size"] = sz2
        asar["file_size"] = os.path.getsize(ap)
        files = []
        def walk(node, prefix):
            if not isinstance(node, dict):
                return
            for name, item in node.get("files", {}).items():
                p = prefix + "/" + name if prefix else name
                if isinstance(item, dict) and "files" in item:
                    walk(item, p)
                else:
                    files.append({"path": p, "size": item.get("size", 0),
                                  "offset": item.get("offset")})
        if tree:
            walk(tree, "")
        asar["file_count"] = len(files)
        asar["files"] = files[:400]
        # 提取 js/json 到 baseline/asar/
        dest = os.path.join(OUT, "asar")
        os.makedirs(dest, exist_ok=True)
        extracted = 0
        for it in files:
            if it["path"].lower().endswith((".js", ".json", ".yml", ".yaml", ".html", ".txt")):
                if it["offset"] is None:
                    continue
                with open(ap, "rb") as f:
                    f.seek(base + it["offset"])
                    blob = f.read(it["size"])
                dp = os.path.join(dest, it["path"].replace("/", "\\"))
                os.makedirs(os.path.dirname(dp), exist_ok=True)
                with open(dp, "wb") as g:
                    g.write(blob)
                extracted += 1
        asar["extracted"] = extracted
res["asar"] = asar

with open(os.path.join(OUT, "azupro_static_stage1.json"), "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)

print(json.dumps({
    "metadata": {k: res["metadata"][k] for k in ("size", "magic_le", "version", "url_count", "domain_count")},
    "metadata_urls": res["metadata"]["urls"][:20],
    "metadata_key_domains": res["metadata"]["key_domains"][:80],
    "pe": {k: (v if "error" in v else {"magic": v["magic"], "sections": v["sections"]}) for k, v in res["pe"].items()},
    "manifest_head": res["manifest_head"][:400],
    "asar": {k: res["asar"].get(k) for k in ("exists", "header_size", "file_size", "file_count", "extracted", "header_error")},
}, ensure_ascii=False, indent=1))
