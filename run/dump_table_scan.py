# -*- coding: utf-8 -*-
"""从 dump.cs 抽出表系统的类定义（TableMgr / TDGameTable / TDLangCommon / TDLangCommonTable 等）。

为什么：`TDGameTable.QueryBool` 走 `TDGame.rowOffset → TableMgr.GetBool(VString)`，
        说明表数据是「一个按 offset 索引的 buffer」；要知道 buffer 从哪来（哪个 bundle / 哪种文件），
        必须读 TableMgr 的字段与方法。

用法：py-run dump_table_scan.py [类名...]   （缺省扫一组关键词）
产物：run/dump_tables.txt（命中的类块全文）
判据：能读到「加载入口方法名 + 数据字段类型（byte[] / TextAsset / string path）」。
"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

DUMP = r"D:\Mau\WorkSpace\azupro\raw\azupro\raw\external\il2cppdumper\dump.cs"
OUT = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\dump_tables2.txt"
KWS = sys.argv[1:] or [
    "class TableMgr",
    "class TDGameTable",
    "class TDLangCommon",
    "class TDLangCommonTable",
    "class TDOriginTextTable",
    "class TDStoryTextTable",
    "class TableBase",
    "class TDTableBase",
]

pat = re.compile(r"^\s*(public|internal|private|protected).*\b(class|struct)\s+(\w+)")
kws = [k.split()[-1] for k in KWS]  # 取类名
print("looking for:", kws, flush=True)

hits = []
cur = None
buf = []
depth = 0
with open(DUMP, "r", encoding="utf-8", errors="replace") as f:
    for lineno, line in enumerate(f, 1):
        s = line.strip()
        if cur is None:
            m = pat.match(line)
            if m and m.group(3) in kws:
                cur = (m.group(3), lineno)
                buf = [line]
                depth = line.count("{") - line.count("}")
                if depth <= 0 and "{" in line:
                    hits.append((cur, "".join(buf)))
                    cur = None
            continue
        buf.append(line)
        depth += line.count("{") - line.count("}")
        if depth <= 0 and "}" in line:
            hits.append((cur, "".join(buf)))
            cur = None
            buf = []

print("hits=%d" % len(hits), flush=True)
with open(OUT, "w", encoding="utf-8") as o:
    for (name, ln), text in hits:
        o.write("// ==== %s @ line %d ====\n" % (name, ln))
        o.write(text)
        o.write("\n\n")
        print("\n// ==== %s @ line %d (%d 行) ====" % (name, ln, text.count("\n")), flush=True)
        # 只打印前 40 行预览
        for l in text.splitlines()[:40]:
            print("   " + l, flush=True)
print("\nwritten", OUT, flush=True)
