# -*- coding: utf-8 -*-
"""在 resources.assets 里找「表数据」：按对象体量排序，看有没有超大 MonoBehaviour / TextAsset。

依据（本轮运行时实锤）：
  - `TableMgr.get_MMapValid()` = **1** ⇒ 表系统加载成功
  - `MemoryMapHelper.TempDirectory = C:/Users/e-hen/AppData/LocalLow/YostarJP/AzurPromiliaJP`
  - `MemoryMapHelper.m_ReadFromMemory = **true**` ⇒ 建流时**不从磁盘读**
  - `File.Exists(<PersistentDataPath>/Config/NewTableMMap/table_data.bytes)` = **false**
  ⇒ 表数据只能来自「内存里已有的 asset」；`GetMMapStream` 的另一分支前缀是
    `Assets/ResourcesAssets/`（= Unity `Resources` 目录）⇒ 它是 **Resources 资源**。

用法：py-run find_table_asset.py [topN]
判据：`resources.assets` 里若存在**几十 MB 的 MonoBehaviour / TextAsset**，即表数据容器。
"""
import os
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

D = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data"
TOPN = int(sys.argv[1]) if len(sys.argv) > 1 else 30

for name in ("resources.assets", "globalgamemanagers.assets", "sharedassets0.assets"):
    p = os.path.join(D, name)
    if not os.path.exists(p):
        print("missing", name, flush=True)
        continue
    print("\n==== %s  %d B ====" % (name, os.path.getsize(p)), flush=True)
    env = UnityPy.load(p)
    rows = []
    for o in env.objects:
        try:
            sz = o.byte_size
        except Exception:
            sz = 0
        rows.append((sz, o.type.name, o.path_id))
    rows.sort(reverse=True)
    tot = {}
    for sz, t, pid in rows:
        tot[t] = tot.get(t, 0) + 1
    print("  objects=%d  types=%s" % (len(rows), dict(sorted(tot.items(), key=lambda x: -x[1])[:10])), flush=True)
    print("  -- 体量 top%d --" % TOPN, flush=True)
    for sz, t, pid in rows[:TOPN]:
        print("   %10d  %-16s path_id=%s" % (sz, t, pid), flush=True)
