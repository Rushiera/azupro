# -*- coding: utf-8 -*-
"""SVC 结构内省（一次看图）。"""
import sys
import UnityPy
import UnityPy.helpers.ArchiveStorageManager as ASM

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ASM.UNITY3D_SIGNATURE = b"#$manjuuunity*!@"
UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
UnityPy.set_assetbundle_decrypt_key(b"z4l23bh5#35h&321")

BUNDLE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\default_package\2e8tn8aorghhzuubqhhja.r"
env = UnityPy.load(BUNDLE)
n = 0
for o in env.objects:
    if o.type.name != "ShaderVariantCollection":
        continue
    tt = o.read_typetree()
    sh = tt.get("m_Shaders")
    print("m_Shaders type:", type(sh), "len:", len(sh))
    e = sh[0]
    print("entry type:", type(e), "len:", len(e) if hasattr(e, "__len__") else "-")
    print("entry repr:", repr(e)[:800])
    for idx, x in enumerate(e):
        print("  [%d] type=%s repr=%s" % (idx, type(x), repr(x)[:500]))
    break
