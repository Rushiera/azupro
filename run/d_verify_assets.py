import os
import UnityPy

BASE = r"D:\Mau\WorkSpace\azupro\raw\azupro\vendor-backup"
CUR = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\resources.assets"
NEEDLES = ('"language"', '"supportedLanguage"')

def show(p):
    if not os.path.exists(p):
        print(f"[missing] {p}")
        return
    size = os.path.getsize(p)
    env = UnityPy.load(p)
    found = False
    for obj in env.objects:
        if obj.type.name != "TextAsset":
            continue
        try:
            d = obj.read()
        except Exception:
            continue
        if (getattr(d, "m_Name", "") or "") != "appConfig":
            continue
        raw = d.m_Script
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "surrogateescape")
        s = raw.decode("utf-8", "replace")
        found = True
        out = []
        for n in NEEDLES:
            i = s.find(n)
            out.append(s[i:i + 60] if i >= 0 else f"{n} MISSING")
        print(f"{os.path.basename(p)} size={size} appConfig_len={len(raw)}")
        for line in out:
            print("   ", line)
    if not found:
        print(f"{os.path.basename(p)} size={size} appConfig NOT FOUND")

for p in (
    os.path.join(BASE, "resources.assets.orig"),
    os.path.join(BASE, "resources.assets.before-lang.bak"),
    CUR,
):
    show(p)
