# -*- coding: utf-8 -*-
"""k224 —— 按关键词列 LurukaPS 协议台账（找「世界实体 / 传送 / 交互 / 商店 / 邮件」这类面有哪些 msgId）。

用法：py-run workspace:azupro/raw/azupro/run/k224_cov_search.py <kw1> [kw2 ...] [--status registered-local]
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

RUN = os.path.dirname(os.path.abspath(__file__))
COV = os.path.join(os.path.dirname(RUN), "raw", "external", "LurukaPS-coverage.json")

argv = sys.argv[1:]
only = None
if "--status" in argv:
    i = argv.index("--status")
    only = argv[i + 1]
    argv = argv[:i] + argv[i + 2:]
kws = [a.lower() for a in argv] or [""]

cov = json.load(open(COV, encoding="utf-8"))
hit = [e for e in cov
       if (only is None or e.get("status") == only)
       and any(k in (e.get("name") or "").lower() or k in (e.get("req") or "").lower()
               or k in (e.get("rsp") or "").lower() for k in kws)]
hit.sort(key=lambda e: e["id"])
print("hit=%d / %d  status=%s" % (len(hit), len(cov), only or "(any)"))
print("| id | name | req | rsp | status |")
print("|--:|:--|:--|:--|:--|")
for e in hit:
    print("| %d | %s | %s | %s | %s |" % (e["id"], e.get("name"), e.get("req"), e.get("rsp"), e.get("status")))
