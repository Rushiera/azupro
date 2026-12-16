# -*- coding: utf-8 -*-
"""k223 —— 把「未接线 msgId」与 LurukaPS 协议台账 + proto 定义join 起来。

用途：决定「先接哪几条」——给出每条未接线请求的：id / name / 台账 status / 请求体 / 应答体 /
      应答体在 proto 里的字段清单（字段号 + 类型 + 名字）。字段清单=拼体的依据，不猜。

用法：py-run workspace:azupro/raw/azupro/run/k223_coverage_join.py [--inv <k222 json>]
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

RUN = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(RUN)
COV = os.path.join(ROOT, "raw", "external", "LurukaPS-coverage.json")
PROTO_DIR = os.path.join(ROOT, "raw", "external", "LurukaPS-src", "LurukaPS-main", "proto", "lua", "proto")
INV = os.path.join(RUN, "k222_union.json")

argv = sys.argv[1:]
if "--inv" in argv:
    INV = argv[argv.index("--inv") + 1]

cov = {e["id"]: e for e in json.load(open(COV, encoding="utf-8"))}
inv = json.load(open(INV, encoding="utf-8"))

proto_src = {}
for fn in os.listdir(PROTO_DIR):
    if fn.endswith(".proto"):
        p = os.path.join(PROTO_DIR, fn)
        proto_src[fn] = open(p, encoding="utf-8", errors="replace").read()

MSG_RE = re.compile(r"message\s+(\w+)\s*\{(.*?)\n\}", re.S)


def find_message(full_name):
    """full_name 形如 cs.SCPing / SCPing；返回 (file, body) 或 None。"""
    short = full_name.split(".")[-1]
    for fn, src in proto_src.items():
        pkg = re.search(r"package\s+([\w.]+);", src)
        if pkg and "." in full_name and pkg.group(1) != full_name.rsplit(".", 1)[0]:
            continue
        m = re.search(r"message\s+%s\s*\{(.*?)\n\}" % re.escape(short), src, re.S)
        if m:
            return fn, m.group(1)
    return None


def fields_of(full_name):
    hit = find_message(full_name)
    if not hit:
        return None, []
    fn, body = hit
    out = []
    for ln in body.splitlines():
        s = ln.strip()
        if not s or s.startswith("//"):
            continue
        m = re.match(r"(?:repeated\s+|optional\s+|required\s+)?([\w.]+)\s+(\w+)\s*=\s*(\d+)", s)
        if m:
            out.append((int(m.group(3)), m.group(1), m.group(2)))
    out.sort()
    return fn, out


rows = []
for r in inv:
    if r["state"] == "FULL":
        continue
    mid = r["msgId"]
    c = cov.get(mid) or {}
    rsp = c.get("rsp") or ""
    fn, fields = fields_of(rsp) if rsp else (None, [])
    rows.append((r, c, rsp, fn, fields))

print("# 未接线清单（附台账 + 应答体字段）")
print()
for r, c, rsp, fn, fields in rows:
    print("## %s %s  rx=%d conns=%d" % (r["state"], r["msgId"], r["rx"], r["conns"]))
    print("- name: %s" % (c.get("name") or r["name"]))
    print("- status(luruka): %s" % c.get("status"))
    print("- req: %s → rsp: %s" % (c.get("req"), rsp))
    if fn:
        print("- proto: %s · rsp 字段 %d 个" % (fn, len(fields)))
        for num, typ, nm in fields:
            print("    %2d  %-28s %s" % (num, typ, nm))
    else:
        print("- proto:（rsp 未在 35 份 proto 中找到）")
    print()

json.dump([{"msgId": r["msgId"], "state": r["state"], "rx": r["rx"], "conns": r["conns"],
            "name": c.get("name") or r["name"], "status": c.get("status"),
            "req": c.get("req"), "rsp": rsp, "proto": fn,
            "rsp_fields": fields} for r, c, rsp, fn, fields in rows],
          open(os.path.join(RUN, "k223_plan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("out=" + os.path.join(RUN, "k223_plan.json"))
