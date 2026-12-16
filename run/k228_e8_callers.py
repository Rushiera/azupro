# -*- coding: utf-8 -*-
"""k228 —— 静态「谁调用这个方法」：扫 PE 里的 E8/E9 rel32，再按 Il2CppDumper 方法表映射到名字。

为什么存在：IDB 损坏（`bad B-tree header`）时 xref 没有 IDA 可用；E8 扫描是同一结论的便宜替代
（判据：命中点落在某方法的地址区间内 → 该方法的区间名即调用者，精度到方法，不到分支）。

用法：
  py-run workspace:azupro/raw/azupro/run/k228_e8_callers.py <GameAssembly.dll> <target_rva_hex> [--max 40]

判据自证：dump.cs 的「调用点 0 命中」这种结论必须能复跑——本工具输出 raw 命中数 + 映射后名字。
"""
import bisect
import json
import os
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RUN = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.abspath(os.path.join(RUN, "..", "raw", "external", "il2cppdumper", "script.json"))


def pe_sections(path):
    with open(path, "rb") as f:
        f.seek(0x3C)
        e_lfanew = struct.unpack("<I", f.read(4))[0]
        f.seek(e_lfanew)
        sig = f.read(4)
        if sig != b"PE\0\0":
            raise SystemExit("not PE")
        f.read(2)  # machine
        nsec = struct.unpack("<H", f.read(2))[0]
        f.read(12)
        opt_size = struct.unpack("<H", f.read(2))[0]
        f.read(2)
        opt = f.read(opt_size)
        base = struct.unpack("<Q", opt[24:32])[0] if len(opt) >= 32 else 0
        secs = []
        for _ in range(nsec):
            raw = f.read(40)
            name = raw[:8].rstrip(b"\0").decode("latin1")
            vsize, va, rawsize, rawoff = struct.unpack("<IIII", raw[8:24])
            secs.append({"name": name, "va": va, "vsize": vsize, "rawsize": rawsize, "rawoff": rawoff})
    return base, secs


def main():
    if len(sys.argv) < 3:
        print("usage: k228_e8_callers.py <GameAssembly.dll> <target_rva_hex> [--max N]")
        return 2
    dll = sys.argv[1]
    target = int(sys.argv[2], 16)
    mx = 40
    if "--max" in sys.argv:
        mx = int(sys.argv[sys.argv.index("--max") + 1])

    base, secs = pe_sections(dll)
    print("image_base=0x%X sections=%s" % (base, [s["name"] for s in secs]))
    text = next((s for s in secs if s["name"] == ".text"), None)
    if not text:
        print("no .text")
        return 1

    # 方法表（RVA 升序）
    sm = json.load(open(SCRIPT, encoding="utf-8"))["ScriptMethod"]
    addrs = sorted({m["Address"] for m in sm})
    by_addr = {}
    for m in sm:
        by_addr.setdefault(m["Address"], m["Name"])

    hits = []
    with open(dll, "rb") as f:
        f.seek(text["rawoff"])
        buf = f.read(text["rawsize"])
    n = len(buf)
    for i in range(n - 5):
        b = buf[i]
        if b != 0xE8 and b != 0xE9:
            continue
        rel = struct.unpack_from("<i", buf, i + 1)[0]
        dst = text["va"] + i + 5 + rel
        if dst == target:
            hits.append(text["va"] + i)

    print("target_rva=0x%X  raw_hits=%d" % (target, len(hits)))
    seen = {}
    for rva in hits:
        j = bisect.bisect_right(addrs, rva) - 1
        owner = addrs[j] if j >= 0 else 0
        name = by_addr.get(owner, "?")
        key = (owner, name)
        seen.setdefault(key, 0)
        seen[key] += 1
    for (owner, name), cnt in sorted(seen.items(), key=lambda kv: -kv[1])[:mx]:
        print("  caller_rva=0x%X  x%d  %s" % (owner, cnt, name[:120]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
