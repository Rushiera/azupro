# -*- coding: utf-8 -*-
"""只读：分析 UnityPy round-trip（不改内容）与原文件的差异分布。
判据：差异只落在尾部 → 布局近似保真；差异分散 → 布局重排。"""
import pathlib
import struct

import UnityPy

P = pathlib.Path(r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\resources.assets")
raw = P.read_bytes()
env = UnityPy.load(str(P))
blob = env.file.save()


def hdr(b):
    meta = struct.unpack("<I", b[20:24])[0]
    fsize = struct.unpack("<Q", b[24:32])[0]
    doff = struct.unpack("<Q", b[32:40])[0]
    unk = struct.unpack("<Q", b[40:48])[0]
    return "meta=%d fsize=%d doff=%d unk=%d" % (meta, fsize, doff, unk)


print("raw  %d | %s" % (len(raw), hdr(raw)))
print("new  %d | %s" % (len(blob), hdr(blob)))

n = min(len(raw), len(blob))
prefix = 0
while prefix < n and raw[prefix] == blob[prefix]:
    prefix += 1
suffix = 0
while suffix < n - prefix and raw[len(raw) - 1 - suffix] == blob[len(blob) - 1 - suffix]:
    suffix += 1
print("prefix=%d suffix=%d mid_raw=%d mid_new=%d" % (prefix, suffix, len(raw) - prefix - suffix, len(blob) - prefix - suffix))

BS = 4096
diff_blocks = []
for off in range(0, n, BS):
    if raw[off:off + BS] != blob[off:off + BS]:
        diff_blocks.append(off)
print("diff_blocks_4k=%d" % len(diff_blocks))
if diff_blocks:
    print("first10=", diff_blocks[:10])
    print("last3=", diff_blocks[-3:])
    # 检查「blob 是 raw 在 prefix 处插入 delta 字节」假设
    delta = len(blob) - len(raw)
    if delta and prefix + delta <= len(blob):
        tail_shift = blob[prefix + delta:] == raw[prefix:]
        print("insert_at_prefix_hypothesis delta=%+d tail_shift_eq=%s" % (delta, tail_shift))
    # 检查「仅末尾追加」假设
    print("prefix_cover_eq=", blob[:len(raw)] == raw if len(blob) >= len(raw) else blob == raw[:len(blob)])
