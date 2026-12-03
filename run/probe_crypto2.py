# -*- coding: utf-8 -*-
"""探可用的 AES 实现（UnityCN bundle 解密需要）。"""
import importlib
for m in ["Crypto", "Crypto.Cipher", "Crypto.Cipher.AES", "cryptography", "cryptography.hazmat.primitives.ciphers", "nacl"]:
    try:
        importlib.import_module(m)
        print(f"  {m}: OK")
    except Exception as e:
        print(f"  {m}: MISSING ({type(e).__name__})")
# 看 UnityPy 里 brute_force_key 源码关键行
import inspect
from UnityPy.helpers import ArchiveStorageManager as A
src = inspect.getsource(A.brute_force_key)
print("---- brute_force_key src (first 40 lines) ----")
print("\n".join(src.splitlines()[:40]))
