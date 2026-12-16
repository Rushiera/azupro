# -*- coding: utf-8 -*-
"""k146：在 home 场景相关 bundle 里找 sceneLevels（BRG 场景数据）资产。

背景：客户端进入 700/Home 后报
  [BRG] Scene Data : Scene/Standalone/StreamingScene/unity_home_pv_art/Visible/Brg/Data/sceneLevels.asset is not valid
判据：若某 bundle 内含名为 sceneLevels/SceneLevels 的对象 → 资产随包（问题在客户端加载/解密）；
      若全无 → 该资产不在 default_package（要从 raw/static 或远端取）。
只读离线，不起游戏。
"""
import json
import sys

import UnityPy
import UnityPy.helpers.ArchiveStorageManager as ASM

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

KEY = b"z4l23bh5#35h&321"
SIG = b"#$manjuuunity*!@"
ASM.UNITY3D_SIGNATURE = SIG
UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
UnityPy.set_assetbundle_decrypt_key(KEY)

ROOT = "D:/SteamLibrary/Game/YostarGames/AZUPRO_JP/AzurPromiliaJP_Data/StreamingAssets/.res/default_package/"
NAMES = "D:/Mau/WorkSpace/azupro/raw/azupro/run/bundle_names.jsonl"

rows = []
with open(NAMES, "r", encoding="utf-8") as f:
    for line in f:
        try:
            r = json.loads(line)
        except Exception:
            continue
        if "home" in (r.get("ab") or "").lower():
            rows.append(r)

print("candidates=%d" % len(rows))
for r in rows:
    p = ROOT + r["file"]
    try:
        env = UnityPy.load(p)
        names = []
        for o in env.objects:
            try:
                d = o.read()
                nm = getattr(d, "m_Name", None) or getattr(d, "name", None) or ""
            except Exception:
                nm = ""
            names.append("%s:%s" % (o.type.name, nm))
        hit = [n for n in names if "scenelevel" in n.lower()]
        print("%s %-90s objects=%d hit=%s" % (r["file"], r["ab"][-90:], len(names), hit or "-"))
        if hit or len(names) <= 6:
            print("    all:", names[:10])
    except Exception as e:
        print("%s %s LOAD_FAIL %s" % (r["file"], r["ab"][-60:], e))
