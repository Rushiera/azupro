# -*- coding: utf-8 -*-
"""只读探针：确认 UnityPy 版本 / 路径 / TextAsset 类形态（不改任何文件）。"""
import sys

print("exe=", sys.executable)
print("py=", sys.version.replace("\n", " "))

import UnityPy  # noqa: E402

print("unitypy_ver=", getattr(UnityPy, "__version__", "?"))
print("unitypy_file=", UnityPy.__file__)

import UnityPy.classes as C  # noqa: E402

for name in ("TextAsset", "MonoBehaviour"):
    cls = getattr(C, name, None)
    print("class %s -> %r" % (name, cls))
    if cls is not None:
        attrs = [a for a in dir(cls) if not a.startswith("_")]
        print("  attrs:", ",".join(attrs[:40]))

print("fallback_ver=", getattr(UnityPy.config, "FALLBACK_UNITY_VERSION", "?"))
