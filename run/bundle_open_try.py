# -*- coding: utf-8 -*-
"""用「本作签名」打开 .r：monkey-patch UnityPy 的 PGR 特化常量后再 load。

背景（2026-12-04 18:12 实测）：
  key = b"z4l23bh5#35h&321"
  AES-ECB(key).encrypt(key_sig) XOR data_sig == **b"#$manjuuunity*!@"**
  —— 不是 UnityPy 里写死的 b"#$unity3dchina!@"（那是 PGR 风格）。
  所以之前所有「PGR 判据」扫描都 0 命中；本脚本把期望签名换成本作的值。

用法：py-run bundle_open_try.py <file.r> [...]
判据：能列出 objects 且 type 名合理（TextAsset / MonoBehaviour …）= blocksInfo 解开了。
"""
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

for path in sys.argv[1:]:
    print("== %s" % path, flush=True)
    try:
        env = UnityPy.load(path)
        print("  objects=%d" % len(env.objects), flush=True)
        from collections import Counter
        c = Counter(o.type.name for o in env.objects)
        print("  types:", dict(c.most_common(12)), flush=True)
        for o in env.objects[:5]:
            try:
                d = o.read()
                name = getattr(d, "m_Name", None)
                print("   - %s pid=%s name=%r" % (o.type.name, o.path_id, name), flush=True)
            except Exception as e:
                print("   - %s pid=%s read-err %r" % (o.type.name, o.path_id, e), flush=True)
    except Exception as e:
        print("  %s: %s" % (type(e).__name__, str(e)[:300]), flush=True)
