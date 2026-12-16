# -*- coding: utf-8 -*-
"""解析 gate UDP 首包：按 4 字节窗口打印 LE/BE 视图 + KCP 头两种候选解释。"""
import json
import struct
import sys

P = r"D:\Mau\WorkSpace\azupro\raw\azupro\run\gate_udp.jsonl"
first = None
for ln in open(P, "r", encoding="utf-8"):
    r = json.loads(ln)
    if r.get("ev") == "udp":
        first = r
        break
b = bytes.fromhex(first["hex"])
out = []
out.append("len=%d peer=%s" % (len(b), first.get("peer")))
out.append("--- 4-byte windows (off: LE / BE) ---")
for off in range(0, min(64, len(b) - 3), 4):
    ch = b[off:off + 4]
    out.append("%02d: %s  LE=%-12d BE=%-12d" % (off, ch.hex(), struct.unpack("<I", ch)[0], struct.unpack(">I", ch)[0]))
out.append("--- tail 16 ---")
out.append(b[-16:].hex())
out.append("--- kcp-header candidates ---")
# A: 标准 ikcpconv: conv(4) cmd(1) frg(1) wnd(2) ts(4) sn(4) una(4) len(4)
if len(b) >= 24:
    conv, cmd, frg, wnd, ts, sn, una, ln = struct.unpack("<IBBHIIII", b[:24])
    out.append("A std@0: conv=%d cmd=%d frg=%d wnd=%d ts=%d sn=%d una=%d len=%d (24+len=%d vs %d)" % (conv, cmd, frg, wnd, ts, sn, una, ln, 24 + ln, len(b)))
# B: 多 8 字节前缀
if len(b) >= 32:
    conv, cmd, frg, wnd, ts, sn, una, ln = struct.unpack("<IBBHIIII", b[8:32])
    out.append("B std@8: conv=%d cmd=%d frg=%d wnd=%d ts=%d sn=%d una=%d len=%d (32+len=%d vs %d)" % (conv, cmd, frg, wnd, ts, sn, una, ln, 32 + ln, len(b)))
# C: conv 8 字节 + 24 头
if len(b) >= 32:
    out.append("C @8 raw: %s" % b[8:40].hex() if len(b) >= 40 else "")
# 统计可打印比例（判断载荷是否加密/压缩）
pay = b[32:]
if pay:
    printable = sum(1 for x in pay if 32 <= x < 127)
    out.append("payload@32: len=%d printable=%d/%d" % (len(pay), printable, len(pay)))
    out.append("payload head: %s" % pay[:48].hex())

sys.stdout.write("\n".join(out).encode("ascii", "replace").decode("ascii") + "\n")
