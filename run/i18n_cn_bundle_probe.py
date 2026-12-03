# -*- coding: utf-8 -*-
"""只读：抽样测国服 .r 文件能否被 UnityPy 直接读（判断国服 bundle 是否加密）。
对照：日服同目录 .r 全部 'BundleFile is encrypted'（上工-10 实测 4,064 个全失败）。"""
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import UnityPy

UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.0f1"

CN = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AzurPromilia\AzurPromilia_Game\AzurPromilia_Data\StreamingAssets\.res")
JP = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res")

for label, root, n in (("CN", CN, 12), ("JP", JP, 4)):
    pkg = root / "default_package"
    if not pkg.is_dir():
        print("%s: no default_package at %s" % (label, pkg))
        continue
    files = sorted([p for p in pkg.glob("*.r")], key=lambda p: p.stat().st_size)
    print("== %s default_package: total_r=%d, probing %d ==" % (label, len(list(pkg.glob('*.r'))), n))
    for p in files[:n]:
        try:
            env = UnityPy.load(str(p))
            names = []
            for obj in env.objects[:5]:
                try:
                    names.append("%s:%s" % (obj.type.name, getattr(obj.read(), "m_Name", "")[:24]))
                except Exception as exc:  # noqa: BLE001
                    names.append("%s:<read_err %s>" % (obj.type.name, type(exc).__name__))
            print("  OK   %-26s %8d B  %s" % (p.name, p.stat().st_size, "; ".join(names)))
        except Exception as exc:  # noqa: BLE001
            print("  FAIL %-26s %8d B  %s: %s" % (p.name, p.stat().st_size, type(exc).__name__, str(exc)[:90]))
