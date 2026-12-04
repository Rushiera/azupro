# -*- coding: utf-8 -*-
"""k91：用 UnityCN key 试解一个 .r 包（A/B 对照）。

用法：python k91_key_verify.py <bundle> <key|-> [maxobj]
key 传 - 表示不设 key（对照臂）。
判据：设 key 后 objects > 0（且不给 key 时报 BundleFile is encrypted / 0 对象）。
"""
import sys
import traceback

import UnityPy

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

path = sys.argv[1]
key = sys.argv[2] if len(sys.argv) > 2 else "-"
maxobj = int(sys.argv[3]) if len(sys.argv) > 3 else 10

print("bundle =", path)
print("key    =", "<none>" if key == "-" else repr(key))
if key != "-":
    UnityPy.set_assetbundle_decrypt_key(key)

try:
    env = UnityPy.load(path)
    objs = list(env.objects)
    print("objects =", len(objs))
    kinds = {}
    for o in objs:
        kinds[o.type.name] = kinds.get(o.type.name, 0) + 1
    print("kinds   =", dict(sorted(kinds.items(), key=lambda kv: -kv[1])[:maxobj]))
    for o in objs[:maxobj]:
        try:
            print("   -", o.type.name, o.path_id)
        except Exception as exc:  # noqa: BLE001
            print("   -", o.type.name, "path_id read fail:", exc)
except Exception:
    print("LOAD_FAILED")
    print(traceback.format_exc()[-1500:])
