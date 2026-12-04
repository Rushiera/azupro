# -*- coding: utf-8 -*-
"""k92：全库 blocksInfo 扫描 —— 解出每个 .r 的 block 表与 node 表（资源清单）。

用法：python k92_scan_all.py <dir> [out.json] [limit]
判据：blocksInfo LZ4 解出 us 字节 + block 表铺满 + node 名可读；失败包单独计数。
产出：node 清单（bundle / name / offset / size）+ 统计（成功率 / 块数 / 总字节）。
"""
import glob
import json
import os
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import lz4.block


def parse_header(buf):
    (version,) = struct.unpack_from(">I", buf, 8)
    pos = 12

    def cstr(p):
        end = buf.index(b"\x00", p)
        return buf[p:end].decode("latin1"), end + 1

    uv, pos = cstr(pos)
    ur, pos = cstr(pos)
    (size,) = struct.unpack_from(">q", buf, pos)
    pos += 8
    (cs,) = struct.unpack_from(">I", buf, pos)
    pos += 4
    (us,) = struct.unpack_from(">I", buf, pos)
    pos += 4
    (flags,) = struct.unpack_from(">I", buf, pos)
    pos += 4
    return {"cs": cs, "us": us, "flags": flags, "pos": pos, "size": size}


def read_blocks_info(buf, h):
    tries = [0x80] + list(range(h["pos"], 0x100))
    for st in tries:
        if st + h["cs"] > len(buf):
            continue
        try:
            plain = lz4.block.decompress(buf[st:st + h["cs"]], uncompressed_size=h["us"])
        except Exception:  # noqa: BLE001
            continue
        if len(plain) != h["us"] or len(plain) < 0x18:
            continue
        (bc,) = struct.unpack_from(">i", plain, 0x10)
        if not (0 < bc <= 65536):
            continue
        off = 0x14 + bc * 10
        if off + 4 > len(plain):
            continue
        (nc,) = struct.unpack_from(">i", plain, off)
        if not (0 <= nc <= 1 << 20):
            continue
        off += 4
        nodes = []
        try:
            for _ in range(nc):
                o, s, f = struct.unpack_from(">qqI", plain, off)
                off += 20
                end = plain.index(b"\x00", off)
                name = plain[off:end].decode("latin1")
                off = end + 1
                nodes.append((name, o, s, f))
        except Exception:  # noqa: BLE001
            return None
        blocks = [struct.unpack_from(">IIH", plain, 0x14 + i * 10) for i in range(bc)]
        return {"start": st, "blocks": blocks, "nodes": nodes}
    return None


root = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else None
limit = int(sys.argv[3]) if len(sys.argv) > 3 else 0

files = sorted(glob.glob(os.path.join(root, "*.r")))
if limit:
    files = files[:limit]
print("scan dir =", root, "files =", len(files))

ok = 0
fail = 0
fail_samples = []
node_total = 0
data_total = 0
records = []
starts = {}
for p in files:
    with open(p, "rb") as fh:
        buf = fh.read(0x20000)
    h = parse_header(buf)
    r = read_blocks_info(buf, h)
    name = os.path.basename(p)
    if not r:
        fail += 1
        if len(fail_samples) < 5:
            fail_samples.append((name, h["cs"], h["us"], hex(h["flags"])))
        continue
    ok += 1
    starts[r["start"]] = starts.get(r["start"], 0) + 1
    node_total += len(r["nodes"])
    data_total += sum(b[0] for b in r["blocks"])
    records.append({"bundle": name,
                    "blocks": len(r["blocks"]),
                    "decoded": sum(b[0] for b in r["blocks"]),
                    "nodes": [{"name": n, "off": o, "size": s, "flags": f} for n, o, s, f in r["nodes"]]})

print("blocksInfo OK = %d / %d  (fail=%d)" % (ok, len(files), fail))
print("start 分布 =", dict(sorted(starts.items())))
print("node 总数 = %d  · 解码字节合计 = %d (%.2f GB)" % (node_total, data_total, data_total / 1024 ** 3))
for s in fail_samples:
    print("  fail sample:", s)

if out:
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"dir": root, "files": len(files), "ok": ok, "fail": fail,
                   "start_dist": {str(k): v for k, v in starts.items()},
                   "nodes": node_total, "decoded_bytes": data_total,
                   "bundles": records}, fh, ensure_ascii=False)
    print("written:", out)
