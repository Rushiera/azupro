# -*- coding: utf-8 -*-
"""国服明文资源扫描：字体集 / 设置类 / TMP 图集，并与日服比对。

目的：判断「日服客户端是否本就带简体中文语言资源」，以及国服多出什么。
判据：
  - Font / TMP_FontAsset / Texture2D(atlas) 名字清单
  - MonoBehaviour 名为 AzurSettings / YooAssetSettings / TMP Settings 的 raw 字节里的可打印串（找 language / zh / jp）
"""
import os, re, json
import UnityPy

UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.0f1"
CN = r"D:\SteamLibrary\Game\YostarGames\AzurPromilia\AzurPromilia_Game\AzurPromilia_Data\resources.assets"
JP = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\resources.assets"

FONTISH = ("font", "sdf", "atlas", "han", "sc", "jp", "zh", "tc")
SETTINGS = ("AzurSettings", "YooAssetSettings", "TMP Settings", "GlobalSerializationConfig")

def scan(path, tag):
    env = UnityPy.load(path)
    fonts = []
    settings = []
    for obj in env.objects:
        t = obj.type.name if hasattr(obj.type, "name") else str(obj.type)
        try:
            nm = (obj.peek_name() or "")
        except Exception:
            nm = ""
        nm = nm.encode("utf-8", "replace").decode("utf-8", "replace")
        low = nm.lower()
        if t in ("Font", "MonoBehaviour") and t == "Font":
            fonts.append({"type": t, "name": nm})
        elif t == "Texture2D" and any(k in low for k in FONTISH):
            fonts.append({"type": t, "name": nm})
        if t == "MonoBehaviour" and nm in SETTINGS:
            try:
                d = obj.read()
                raw = bytes(getattr(d, "m_RawData", b"") or b"")
            except Exception:
                raw = b""
            if not raw:
                try:
                    raw = bytes(obj.get_raw_data())
                except Exception:
                    raw = b""
            strs = re.findall(rb"[\x20-\x7e]{4,}", raw)
            settings.append({"name": nm, "raw_bytes": len(raw),
                             "strings": [s.decode("ascii", "replace") for s in strs[:120]]})
    del env
    return {"tag": tag, "fonts": fonts, "settings": settings}

def main():
    cn = scan(CN, "cn")
    jp = scan(JP, "jp")
    out = {"cn": cn, "jp": jp}
    with open(r"D:\Mau\WorkSpace\azupro\raw\azupro\run\font_settings_cmp.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    for side in (cn, jp):
        print(f"=== {side['tag']} fonts ({len(side['fonts'])}) ===")
        for x in side["fonts"]:
            print("   ", x["type"], "|", x["name"])
        print(f"--- {side['tag']} settings ---")
        for s in side["settings"]:
            print("   ", s["name"], s["raw_bytes"], "B")
            print("     strs:", s["strings"][:40])
    # 差集
    cs = {(x["type"], x["name"]) for x in cn["fonts"]}
    js = {(x["type"], x["name"]) for x in jp["fonts"]}
    print("only_cn_fonts:", sorted(cs - js))
    print("only_jp_fonts:", sorted(js - cs))
    print("out ok")

main()
