# -*- coding: utf-8 -*-
"""细分报告：resourcesassets / resourceslang / program 下的二级目录分布 + 表类候选。

用法：py-run bundle_index_report2.py
判据：能说出「表数据最可能在哪几个 bundle」并给出包名。
"""
import json
import sys
from collections import Counter, defaultdict

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

J = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\bundle_names.jsonl"
recs = []
with open(J, "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if line:
            recs.append(json.loads(line))

print("records=%d err=%d" % (len(recs), sum(1 for r in recs if "err" in r)), flush=True)

# 1) resourcesassets_<seg4> 与 resourceslang_<seg4> 分布
for root in ("d_assets_resourcesassets_", "d_sh_assets_resourcesassets_",
             "d_assets_resourceslang_", "d_sh_assets_resourceslang_",
             "d_assets_program_", "d_assets_arts_", "d_sh_assets_arts_"):
    sub = [r for r in recs if (r.get("ab") or "").startswith(root)]
    if not sub:
        continue
    c = Counter()
    sz = defaultdict(int)
    for r in sub:
        rest = r["ab"][len(root):]
        k = rest.split("_")[0]
        c[k] += 1
        sz[k] += r.get("size", 0)
    print("\n== %s*  %d 包 %.2f MB ==" % (root, len(sub), sum(sz.values()) / 1048576.0), flush=True)
    for k, n in c.most_common(30):
        print("   %-34s %5d 包 %8.2f MB" % (k, n, sz[k] / 1048576.0), flush=True)

# 2) resourceslang 全部（看清 chs/jp 各自有哪些件）
print("\n== resourceslang 全量（17 包左右） ==", flush=True)
for r in sorted([x for x in recs if "resourceslang_" in (x.get("ab") or "")], key=lambda x: x["ab"]):
    print("  %9d %-58s mb=%d  %s" % (r["size"], r["ab"], (r.get("types") or {}).get("MonoBehaviour", 0), r["file"]), flush=True)

# 3) 名字里带「表」语义的候选
print("\n== 表类候选（table/newtable/basedata/datatable/configdata） ==", flush=True)
KWS = ("newtable", "table", "basedata", "datatable", "configdata", "staticdata")
seen = 0
for r in recs:
    ab = (r.get("ab") or "").lower()
    if any(k in ab for k in KWS):
        if "_tablecloth" in ab or "tablecloth" in ab or "alchemytable" in ab or "diningtable" in ab:
            continue
        t = r.get("types") or {}
        print("  %9d mb=%-5d %-56s %s" % (r["size"], t.get("MonoBehaviour", 0), r["ab"][:110], r["file"]), flush=True)
        seen += 1
        if seen > 60:
            break
print("  候选 %d 条" % seen, flush=True)

# 4) 文本类：TextAsset 密集的包（文本表若是 TextAsset 会在这里）
print("\n== TextAsset 密集包 top20（按个数） ==", flush=True)
ta = [(r, (r.get("types") or {}).get("TextAsset", 0)) for r in recs]
ta = [x for x in ta if x[1] > 0]
ta.sort(key=lambda x: -x[1])
for r, n in ta[:20]:
    print("  %5d 个 TextAsset  %9d B  %s" % (n, r["size"], (r.get("ab") or "")[:110]), flush=True)
print("  含 TextAsset 的包共 %d 个" % len(ta), flush=True)
