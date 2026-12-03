# -*- coding: utf-8 -*-
"""探针：python 环境里有没有解析 UnityFS / LZ4 的件。"""
import importlib, sys
print("python:", sys.version.split()[0])
for m in ["lz4", "lz4.block", "UnityPy", "unitypy", "brotli", "zstandard", "msgpack"]:
    try:
        importlib.import_module(m)
        print(f"  {m}: OK")
    except Exception as e:
        print(f"  {m}: MISSING ({type(e).__name__})")
