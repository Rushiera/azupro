# -*- coding: utf-8 -*-
"""扫明文 Unity 序列化文件里的 MonoBehaviour 名字 / Font / Texture，定位文本表与字体。

修：名字里可能有非法 UTF-8（surrogate）→ 统一清洗后再落 json。
"""
import os, json, collections
import UnityPy

UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.0f1"

DATA = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data"
FILES = ["resources.assets", "sharedassets0.assets", "level0"]
KEY = ("local", "lang", "text", "table", "string", "word", "i18", "dialog", "msg", "tip", "font", "char", "sdf", "fontasset")

def clean(s):
    if not isinstance(s, str):
        return str(s)
    return s.encode("utf-8", "replace").decode("utf-8", "replace")

def main():
    out = {"files": {}, "hits": [], "fonts": [], "names": {}}
    for fn in FILES:
        p = os.path.join(DATA, fn)
        if not os.path.isfile(p):
            continue
        env = UnityPy.load(p)
        th = collections.Counter()
        names = []
        for obj in env.objects:
            t = obj.type.name if hasattr(obj.type, "name") else str(obj.type)
            th[t] += 1
            try:
                nm = clean(obj.peek_name() or "")
            except Exception:
                nm = ""
            if t == "MonoBehaviour":
                names.append(nm)
            low = nm.lower()
            if t in ("MonoBehaviour", "Font", "Texture2D") and any(k in low for k in KEY):
                out["hits"].append({"file": fn, "type": t, "name": nm, "pathid": obj.path_id})
            if t in ("Font", "Texture2D") and ("font" in low or "sdf" in low or t == "Font"):
                out["fonts"].append({"file": fn, "type": t, "name": nm})
        out["files"][fn] = {"types": dict(th.most_common(30))}
        out["names"][fn] = names[:3000]
        del env
        print(f"{fn}: {th.most_common(6)}")
        print("   mono names sample:", [n for n in names[:40]])
    outp = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\plain_assets_jp.json"
    with open(outp, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("hits:", len(out["hits"]))
    for h in out["hits"][:60]:
        print("  HIT", h)
    for f in out["fonts"][:30]:
        print("  FONT", f)
    print("out=", outp)

main()
