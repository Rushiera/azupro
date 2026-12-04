# -*- coding: utf-8 -*-
"""用 UnityPy 触发加密 bundle 的 LookupError，取出**权威的** key_sig / data_sig。

为什么：上工-12 记录的 KEY_SIG/DATA_SIG 是手算偏移读出来的，疑似跨了 data/key 边界；
UnityPy 的异常消息里的两个值来自它自己的读取代码，是唯一权威。
"""
import sys

import UnityPy

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"

for p in sys.argv[1:]:
    print("== %s" % p)
    try:
        env = UnityPy.load(p)
        print("  loaded objects:", len(env.objects))
    except Exception as e:
        print("  %s: %s" % (type(e).__name__, e))
