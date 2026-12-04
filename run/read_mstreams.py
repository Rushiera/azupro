# -*- coding: utf-8 -*-
"""读 MemoryMapHelper.m_Streams（List<IMMapViewStream>）的每个 stream.path。

用法：read_mstreams.py [m_Streams_addr]
  - 地址缺省时从 statics Azur.Core.MMap MemoryMapHelper 现取
  - 纯 peek（只读），不 invoke

布局（dump.cs：MemoryMapHelper / LittleEndianStream / NormalFileStream）：
  List<T>:            +0x10 _items(T[]) · +0x18 _size · +0x1C _version
  数组:               +0x18 max_length · +0x20 起元素（指针 8 B）
  LittleEndianStream: <path> @0x38 · contentStart @0x40 · m_ReadFromMemory @0x44
  NormalFileStream:   <path> @0x18 · contentStart @0x20 · readFromMemory @0x10
  String:             +0x10 length · +0x14 UTF-16

🔴 peek 是裸解引用：坏地址直接崩进程（2026-12-04 实测：读一个未对齐的 path 指针
   把游戏打死）。因此本脚本对每个候选指针做**不依赖 peek 的预检**：
   ① 8 字节对齐（未对齐 = 脏数据，跳过）② 地址范围 ③ 首读只取 0x20 头，
   头不合法（klass/monitor/length）即放弃，不再深入。
   peek 单次上限 < 272（128 稳），长字符串分段读。

注：agent 的 statics 回执对 string 值不加转义（`"TempDirectory":""C:/..."`），
    整包 json.loads 会失败 → 本脚本对回执做 raw 兜底 + 正则提取。
"""
import json
import re
import sys
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"
PEEK_MAX = 128


def cmd_raw(**kw):
    req = urllib.request.Request(AGENT, data=json.dumps(kw).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.read().decode("utf-8", "replace")


def cmd(**kw):
    txt = cmd_raw(**kw)
    try:
        return json.loads(txt)
    except Exception:
        return {"ok": False, "raw": txt}


def peek(addr, n):
    n = min(int(n), PEEK_MAX)
    r = cmd(cmd="peek", addr=addr, len=n)
    hx = r.get("hex")
    if not hx:
        m = re.search(r'"hex":"([0-9a-fA-F]*)"', r.get("raw", ""))
        hx = m.group(1) if m else ""
    if not hx:
        raise RuntimeError("peek fail %s: %s" % (addr, str(r)[:160]))
    return bytes.fromhex(hx)


def u32(b, off):
    return int.from_bytes(b[off:off + 4], "little")


def u64(b, off):
    return int.from_bytes(b[off:off + 8], "little")


def plausible(p):
    return 0x10000 <= p < 0x7FFFFFFFFFFF


def read_str(p):
    """返回 (s, ln)。脏指针（未对齐 / 头不合法）返回 (None, 负数)。"""
    if p % 8 != 0:
        return None, -1          # 未对齐 → 脏数据，根本不读
    try:
        h = peek(hex(p), 0x20)
    except Exception:
        return None, -2
    kl = u64(h, 0)
    mon = u64(h, 8)
    ln = u32(h, 0x10)
    if not (0x10000000 <= kl <= 0x7FFFFFFFFFFF) or mon != 0:
        return None, -3          # 头不像托管对象
    if not (0 < ln <= 512):
        return None, ln
    total = 0x14 + ln * 2
    buf = b""
    off = 0
    while off < total:
        n = min(PEEK_MAX, total - off)
        buf += peek(hex(p + off), n)
        off += n
    return buf[0x14:0x14 + ln * 2].decode("utf-16-le", "replace"), ln


def main():
    if len(sys.argv) > 1:
        addr = int(sys.argv[1], 16)
    else:
        r = cmd(cmd="statics", ns="Azur.Core.MMap", name="MemoryMapHelper")
        raw = r.get("raw", "")
        st = r.get("statics") or {}
        if st.get("m_Streams"):
            addr = int(st["m_Streams"], 16)
            print("m_Streams = 0x%x" % addr)
            print("m_ReadFromMemory =", st.get("m_ReadFromMemory"))
            print("TempDirectory =", st.get("TempDirectory"))
        else:
            m = re.search(r'"m_Streams":"(0x[0-9a-fA-F]+)"', raw)
            if not m:
                print("!! statics 未取到 m_Streams；原文:", raw[:300])
                return
            addr = int(m.group(1), 16)
            rf = re.search(r'"m_ReadFromMemory":"([^"]*)"', raw)
            print("m_Streams = 0x%x  (raw 提取)" % addr)
            print("m_ReadFromMemory =", rf.group(1) if rf else "?")

    head = peek(hex(addr), 0x20)
    items = u64(head, 0x10)
    size = u32(head, 0x18)
    print("List klass=0x%x items=0x%x size=%d version=%d"
          % (u64(head, 0), items, size, u32(head, 0x1C)))
    if not plausible(items) or not (0 <= size <= 64):
        print("!! items/size 不合理，停")
        return

    arr = peek(hex(items), 0x20 + max(size, 1) * 8)
    print("items[] klass=0x%x len=%d" % (u64(arr, 0), u32(arr, 0x18)))

    for i in range(size):
        p = u64(arr, 0x20 + i * 8)
        print("--- [%d] obj=0x%x" % (i, p))
        if not plausible(p) or p % 8 != 0:
            print("    !! 指针不合理（范围/对齐）")
            continue
        ob = peek(hex(p), 0x48)
        print("    klass=0x%x" % u64(ob, 0))
        hit = None
        for off, name in ((0x38, "LittleEndian.path@0x38"),
                          (0x18, "NormalFile.path@0x18")):
            sp = u64(ob, off)
            if not plausible(sp) or sp % 8 != 0:
                print("    %s -> 0x%x (跳过: 范围/对齐)" % (name, sp))
                continue
            try:
                s, ln = read_str(sp)
            except Exception as e:
                print("    %s -> read fail %s" % (name, e))
                continue
            if s is None:
                print("    %s -> 头不合法 (code=%d)" % (name, ln))
                continue
            print("    %s -> len=%d %r" % (name, ln, s))
            if hit is None:
                hit = (off, s)
        if hit:
            off, s = hit
            if off == 0x38:
                extra = "contentStart=%d readFromMemory=%d" % (u32(ob, 0x40), ob[0x44])
            else:
                extra = "contentStart=%d readFromMemory=%d" % (u32(ob, 0x20), ob[0x10])
            print("    => PATH: %s | %s" % (s, extra))


if __name__ == "__main__":
    main()
