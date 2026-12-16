# -*- coding: utf-8 -*-
"""k182_dump_index.py —— dump.cs 类型索引 + 关键词检索 + 类块打印（静态线，不起游戏）。

为什么单独一个：dump.cs 130 MB / 2.2M 行，text-read_lines 报行数超限、text-grep 只给 ±10 字符；
查「某个类存不存在 / 它有哪些字段与方法 / 某个名字在哪」需要按类粒度的入口。

用法：
  py-run workspace:azupro/raw/azupro/run/k182_dump_index.py --build
  py-run workspace:azupro/raw/azupro/run/k182_dump_index.py --kw input,action      # 类名/基类命中（忽略大小写）
  py-run workspace:azupro/raw/azupro/run/k182_dump_index.py --ns Unity.InputSystem # 按命名空间子串列类
  py-run workspace:azupro/raw/azupro/run/k182_dump_index.py --show PlayerInput     # 打印类块（含字段/方法/RVA 行号）
  py-run workspace:azupro/raw/azupro/run/k182_dump_index.py --grep InputAction --limit 80   # 全文关键词 + 行号 + 所属类

判据：--kw / --ns / --show 输出带行号即可回到 k165_dump_slice.py 复核原文；
      0 命中明确打 NOT_FOUND（不是错误）。
边界：只读 dump.cs；索引落 raw/dump-index/types.json（可重建）。
"""
import json
import os
import re
import sys

RUN = os.path.dirname(os.path.abspath(__file__))
DUMP = os.path.join(RUN, "..", "raw", "external", "il2cppdumper", "dump.cs")
IDX = os.path.join(RUN, "..", "raw", "dump-index", "types.json")

RE_NS = re.compile(r"^// Namespace: (.+)$")
RE_TYPE = re.compile(
    r"^\s*(?:\[[^\]]*\]\s*)*"
    r"(?:(?:public|internal|private|protected)\s+)?"
    r"(?:(?:sealed|abstract|static|readonly|ref|partial)\s+)*"
    r"(class|struct|enum|interface)\s+"
    r"([^\s:{(]+)"
    r"(?:\s*:\s*([^/{]+?))?"
    r"\s*(?://\s*TypeDefIndex:\s*(\d+))?\s*$"
)


def build():
    types = []
    ns = ""
    with open(DUMP, encoding="utf-8", errors="replace") as f:
        for lineno, line in enumerate(f, 1):
            m = RE_NS.match(line.rstrip("\r\n"))
            if m:
                ns = m.group(1).strip()
                continue
            m = RE_TYPE.match(line.rstrip("\r\n"))
            if m:
                kind, name, base, tdi = m.group(1), m.group(2), (m.group(3) or "").strip(), m.group(4)
                types.append({"l": lineno, "ns": ns, "k": kind, "n": name, "b": base, "tdi": tdi or ""})
    os.makedirs(os.path.dirname(IDX), exist_ok=True)
    with open(IDX, "w", encoding="utf-8") as f:
        json.dump(types, f, ensure_ascii=False)
    print("BUILD_OK types=%d -> %s" % (len(types), IDX))
    return 0


def load():
    if not os.path.exists(IDX):
        build()
    with open(IDX, encoding="utf-8") as f:
        return json.load(f)


def show_block(lineno):
    depth = 0
    seen = False
    out = []
    with open(DUMP, encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f, 1):
            if i < lineno:
                continue
            out.append("%d:%s" % (i, line.rstrip("\n")))
            depth += line.count("{") - line.count("}")
            if "{" in line:
                seen = True
            if seen and depth <= 0:
                break
            if len(out) > 4000:
                out.append("[TRUNC 4000 lines]")
                break
    return "\n".join(out)


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if "--build" in argv:
        return build()
    types = load()

    if "--kw" in argv:
        kws = [s.strip().lower() for s in argv[argv.index("--kw") + 1].split(",") if s.strip()]
        hits = [t for t in types if any(k in t["n"].lower() or k in t["b"].lower() for k in kws)]
        print("kw=%s hits=%d (of %d types)" % (kws, len(hits), len(types)))
        by_ns = {}
        for t in hits:
            by_ns.setdefault(t["ns"] or "-", []).append(t)
        for ns in sorted(by_ns):
            print("[%s]" % ns)
            for t in by_ns[ns][:80]:
                print("  %7d %s %s%s" % (t["l"], t["k"], t["n"], (" : " + t["b"]) if t["b"] else ""))
            if len(by_ns[ns]) > 80:
                print("  ... (+%d)" % (len(by_ns[ns]) - 80))
        return 0

    if "--ns" in argv:
        sub = argv[argv.index("--ns") + 1].lower()
        hits = [t for t in types if sub in t["ns"].lower()]
        print("ns~=%r hits=%d" % (sub, len(hits)))
        for t in hits[:200]:
            print("  %7d %s %s" % (t["l"], t["k"], t["n"]))
        return 0

    if "--show" in argv:
        names = [s.strip() for s in argv[argv.index("--show") + 1].split(",") if s.strip()]
        for nm in names:
            hits = [t for t in types if t["n"] == nm]
            if not hits:
                hits = [t for t in types if nm.lower() in t["n"].lower()]
            if not hits:
                print("NOT_FOUND %s" % nm)
                continue
            for t in hits[:3]:
                print("===== %s %s.%s (line %d, tdi=%s) =====" % (t["k"], t["ns"], t["n"], t["l"], t["tdi"]))
                print(show_block(t["l"]))
        return 0

    if "--grep" in argv:
        kw = argv[argv.index("--grep") + 1]
        limit = int(argv[argv.index("--limit") + 1]) if "--limit" in argv else 100
        # 行号 -> 所属类型（用索引二分）
        starts = [t["l"] for t in types]
        import bisect
        n = 0
        with open(DUMP, encoding="utf-8", errors="replace") as f:
            for lineno, line in enumerate(f, 1):
                if kw in line:
                    i = bisect.bisect_right(starts, lineno) - 1
                    owner = types[i]["n"] if i >= 0 else "-"
                    print("%7d [%s] %s" % (lineno, owner, line.rstrip("\n")[:160]))
                    n += 1
                    if n >= limit:
                        print("[TRUNC limit=%d]" % limit)
                        break
        print("grep=%r hits=%d" % (kw, n))
        if n == 0:
            print("NOT_FOUND（0 命中，不是错误）")
        return 0

    print("usage: k182_dump_index.py --build | --kw a,b | --ns X | --show Name[,Name2] | --grep KW [--limit N]")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
