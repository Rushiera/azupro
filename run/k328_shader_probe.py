# -*- coding: utf-8 -*-
"""Shader 对象探针：解主 shader 包，看 Shader 对象在 UnityPy 里能读到什么。

用法：py-run k328_shader_probe.py [bundle.r] [limit]
"""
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

BUNDLE = sys.argv[1] if len(sys.argv) > 1 else r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\default_package\2e8tn8aorghhzuubqhhja.r"
LIMIT = int(sys.argv[2]) if len(sys.argv) > 2 else 3

env = UnityPy.load(BUNDLE)
print("objects =", len(env.objects))

shaders = [o for o in env.objects if o.type.name == "Shader"]
print("Shader objects =", len(shaders))

for o in shaders[:LIMIT]:
    print("=" * 60)
    print("path_id =", o.path_id)
    try:
        d = o.read()
        print(" read() type:", type(d))
        print(" attrs:", [a for a in dir(d) if not a.startswith("_")][:60])
        for attr in ("m_Name", "m_ParsedForm", "m_SubShaders", "m_KeywordNames"):
            try:
                v = getattr(d, attr, "<missing>")
                print("  %s = %r" % (attr, (str(v)[:200])))
            except Exception as e:
                print("  %s err %r" % (attr, e))
    except Exception as e:
        print(" read() err:", type(e).__name__, str(e)[:300])
    try:
        tt = o.read_typetree()
        print(" typetree keys:", list(tt.keys())[:30] if isinstance(tt, dict) else type(tt))
        if isinstance(tt, dict):
            pf = tt.get("m_ParsedForm")
            print("  m_ParsedForm type:", type(pf))
            if isinstance(pf, dict):
                print("  m_ParsedForm keys:", list(pf.keys())[:30])
                print("  m_Name:", pf.get("m_Name"))
                print("  m_SubShaders n:", len(pf.get("m_SubShaders") or []))
                print("  m_KeywordNames:", (pf.get("m_KeywordNames") or [])[:20])
                pi = pf.get("m_PropInfo")
                if isinstance(pi, dict):
                    print("  m_PropInfo keys:", list(pi.keys())[:10])
                    print("  props n:", len(pi.get("m_Props") or []))
                    for p in (pi.get("m_Props") or [])[:8]:
                        print("    prop:", p)
    except Exception as e:
        print(" typetree err:", type(e).__name__, str(e)[:300])
