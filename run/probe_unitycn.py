# -*- coding: utf-8 -*-
"""探 UnityPy 的 UnityCN / bundle 解密能力面，并尝试对 global-metadata.dat 暴力取 key。

判据：
  - 打印 ArchiveStorageManager 可用成员
  - 打印当前 UnityPy 版本
  - 尝试 brute_force_key(metadata, key_sig, data_sig)
"""
import UnityPy, inspect
print("UnityPy:", getattr(UnityPy, "__version__", "?"))
from UnityPy.helpers import ArchiveStorageManager as A
print("members:", [m for m in dir(A) if not m.startswith("_")])
for name in ("brute_force_key", "set_assetbundle_decrypt_key", "get_unitycn_key"):
    fn = getattr(UnityPy, name, None) or getattr(A, name, None)
    print(f"  {name}: {fn}")
    if fn:
        try:
            print("    sig:", inspect.signature(fn))
        except Exception as e:
            print("    sig?", e)

KEY_SIG = b'q.M*Q6M+G#`}`^<4'
DATA_SIG = b'j\xea\x96\xacB\x9d\x18Q\x8f\xb2=O\xf7\xac>O'
META = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\il2cpp_data\Metadata\global-metadata.dat"

try:
    k = A.brute_force_key(META, KEY_SIG, DATA_SIG)
    print("brute_force_key ->", k)
except Exception as e:
    print("brute_force_key error:", type(e).__name__, e)
