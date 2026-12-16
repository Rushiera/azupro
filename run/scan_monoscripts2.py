# -*- coding: utf-8 -*-
"""从 MonoScript（明文）里提取三类信息：
  1) YooAsset 程序集的全部类名（找 bundle 解密/解密服务类）
  2) Assembly-CSharp 里含 crypt/key/secret/assetbundle/decrypt 的类
  3) 本地化相关精确类（Lang/I18N/Text/Localize + Table 管理）
"""
import UnityPy, json, collections

UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.0f1"
P = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\globalgamemanagers.assets"

env = UnityPy.load(P)
rows = []
for obj in env.objects:
    if obj.type.name != "MonoScript":
        continue
    try:
        d = obj.read()
        rows.append(((getattr(d, "m_AssemblyName", "") or ""),
                     (getattr(d, "m_Namespace", "") or ""),
                     (getattr(d, "m_ClassName", "") or "")))
    except Exception:
        continue
print("total:", len(rows))

yoo = sorted({f"{ns}.{cls}" for asm, ns, cls in rows if asm == "YooAsset"})
print(f"\n=== YooAsset ({len(yoo)}) ===")
for x in yoo:
    print("  ", x)

KW = ("crypt", "key", "secret", "assetbundle", "bundle", "sign")
hit2 = sorted({f"{asm} | {ns}.{cls}" for asm, ns, cls in rows
               if any(k in f"{ns}.{cls}".lower() for k in KW)})
print(f"\n=== crypt/key/bundle 类 ({len(hit2)}) ===")
for x in hit2[:120]:
    print("  ", x)

KW3 = ("lang", "i18n", "localize", "localization", "texttable", "stringtable")
hit3 = sorted({f"{asm} | {ns}.{cls}" for asm, ns, cls in rows
               if any(k in f"{ns}.{cls}".lower() for k in KW3)})
print(f"\n=== 本地化类 ({len(hit3)}) ===")
for x in hit3:
    print("  ", x)

with open(r"D:\Mau\WorkSpace\azupro\raw\azupro\run\monoscripts_localize.json", "w", encoding="utf-8") as f:
    json.dump({"yooasset": yoo, "crypt": hit2, "loc": hit3}, f, ensure_ascii=False, indent=1)
print("\nout ok")
