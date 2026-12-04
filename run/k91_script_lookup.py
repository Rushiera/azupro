# -*- coding: utf-8 -*-
"""k91：用 Il2CppDumper 的 script.json 按 RVA 反查方法名。

用法：python k91_script_lookup.py <script.json> <rva> [rva...]
rva 支持 0x 前缀或十进制。
产物：stdout 每行 JSON（rva / name / signature / type）。
"""
import sys
import json

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

if len(sys.argv) < 3:
    print("usage: k91_script_lookup.py <script.json> <rva> [rva...]")
    raise SystemExit(2)

path = sys.argv[1]
wants = []
for a in sys.argv[2:]:
    wants.append(int(a, 0))

with open(path, "r", encoding="utf-8") as fh:
    data = json.load(fh)

methods = data.get("ScriptMethod") or []
table = {}
for m in methods:
    addr = m.get("Address")
    if isinstance(addr, int):
        table.setdefault(addr, []).append(m)

print(json.dumps({"methods": len(methods), "distinct_addr": len(table)}, ensure_ascii=False))
for w in wants:
    hits = table.get(w) or []
    if not hits:
        print(json.dumps({"rva": hex(w), "addr": w, "hit": 0}, ensure_ascii=False))
        continue
    for m in hits:
        print(json.dumps({"rva": hex(w), "hit": len(hits), "name": m.get("Name"),
                          "type": m.get("TypeName"),
                          "sig": m.get("Signature")}, ensure_ascii=False))
