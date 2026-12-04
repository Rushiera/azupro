# -*- coding: utf-8 -*-
"""k92：解一个 .r 的 blocksInfo + block data（判「加密作用在哪」）。

用法：python k92_unpack_probe.py <bundle>
结构（UnityFS v7+）：
  header（pos 起）→ [UnityCN 头 ~0x54 字节 + 对齐] → blocksInfo(LZ4) → block data（逐块 LZ4）
blocksInfo 明文：0x10 hash + u32 blockCount + blockCount×{u32 usize, u32 csize, u16 flags}
                 + u32 nodeCount + nodeCount×{i64 offset, i64 size, u32 flags, cstr name}
判据：block 表铺满 blocksInfo、node 名可读、逐块 LZ4 解压成功字节数 == usize 之和。
"""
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
    return {"version": version, "size": size, "cs": cs, "us": us, "flags": flags, "pos": pos}


path = sys.argv[1]
with open(path, "rb") as fh:
    data = fh.read()

h = parse_header(data)
print("header:", {k: v for k, v in h.items()})

# 1) 扫 blocksInfo 起点（唯一能 LZ4 解出 us 字节的位置）
bi_start = None
for st in range(h["pos"], 0x200):
    try:
        plain = lz4.block.decompress(data[st:st + h["cs"]], uncompressed_size=h["us"])
    except Exception:  # noqa: BLE001
        continue
    bi_start = st
    break
if bi_start is None:
    print("blocksInfo NOT decompressed -> 加密")
    raise SystemExit(0)
print("blocksInfo start=0x%x len=%d" % (bi_start, len(plain)))

# 2) 解析 blocksInfo
(block_count,) = struct.unpack_from(">i", plain, 0x10)
print("blockCount =", block_count)
off = 0x14
blocks = []
for _ in range(block_count):
    u, c, f = struct.unpack_from(">IIH", plain, off)
    blocks.append((u, c, f))
    off += 10
(node_count,) = struct.unpack_from(">i", plain, off)
off += 4
print("nodeCount =", node_count, " consumed=%d/%d" % (off, len(plain)))
nodes = []
for i in range(node_count):
    o, s, f = struct.unpack_from(">qqI", plain, off)
    off += 20
    end = plain.index(b"\x00", off)
    name = plain[off:end].decode("latin1")
    off = end + 1
    nodes.append((o, s, f, name))
print("nodes (前 6):")
for o, s, f, name in nodes[:6]:
    print("   off=%d size=%d flags=%d  %s" % (o, s, f, name[:80]))
print("nodes (末 3):")
for o, s, f, name in nodes[-3:]:
    print("   off=%d size=%d flags=%d  %s" % (o, s, f, name[:80]))
print("blocks[0..2] =", blocks[:3], " sum(usize)=%d" % sum(b[0] for b in blocks))

# 3) 逐块解压
data_start = bi_start + h["cs"]
print("data start = 0x%x (blocksInfo 后)" % data_start)
pos = data_start
ok = 0
fail = 0
total = 0
for i, (u, c, f) in enumerate(blocks):
    blob = data[pos:pos + c]
    pos += c
    ctype = f & 0x3F
    try:
        if ctype == 3 or ctype == 2:
            plain_b = lz4.block.decompress(blob, uncompressed_size=u)
        elif ctype == 0:
            plain_b = blob
        else:
            plain_b = b""
        if len(plain_b) == u:
            ok += 1
            total += len(plain_b)
        else:
            fail += 1
            if fail <= 2:
                print("  block %d len=%d != %d (ctype=%d)" % (i, len(plain_b), u, ctype))
    except Exception as exc:  # noqa: BLE001
        fail += 1
        if fail <= 3:
            print("  block %d FAIL ctype=%d csize=%d usize=%d : %s" % (i, ctype, c, u, str(exc)[:70]))
print("blocks ok=%d fail=%d  decoded=%d bytes" % (ok, fail, total))
print("VERDICT:", "block data 明文可解" if fail == 0 else "block data 有加密/非 LZ4")
