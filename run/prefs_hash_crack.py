# -*- coding: utf-8 -*-
"""只读：对已知 Unity PlayerPrefs key/_h 对，测试常见 32 位哈希算法。"""
import struct
import zlib

PAIRS = [
    ("Screenmanager Resolution Width", 182942802),
    ("Screenmanager Resolution Height", 2627697771),
    ("local_package_version1.0.0.16", 2708080272),
    ("YoSDK_CommonInfo__", 404288620),
    ("YoSDK_UserInfo__", 251474384),
    ("YoSDK_InitInfo__", 2428683067),
    ("YoSDK_InitInfo_jp", 3430975841),
    ("Screenmanager Fullscreen mode", 3630240806),
    ("unity.player_session_count", 922449978),
    ("unity.player_sessionid", 1351336811),
]


def fnv1a32(b):
    h = 0x811C9DC5
    for c in b:
        h ^= c
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


def fnv1_32(b):
    h = 0x811C9DC5
    for c in b:
        h = (h * 0x01000193) & 0xFFFFFFFF
        h ^= c
    return h


def djb2(b):
    h = 5381
    for c in b:
        h = ((h * 33) + c) & 0xFFFFFFFF
    return h


def djb2_xor(b):
    h = 5381
    for c in b:
        h = ((h * 33) ^ c) & 0xFFFFFFFF
    return h


def sdbm(b):
    h = 0
    for c in b:
        h = (c + (h << 6) + (h << 16) - h) & 0xFFFFFFFF
    return h


def jenkins(b):
    h = 0
    for c in b:
        h = (h + c) & 0xFFFFFFFF
        h = (h + (h << 10)) & 0xFFFFFFFF
        h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF
    h ^= h >> 11
    h = (h + (h << 15)) & 0xFFFFFFFF
    return h


def murmur3_32(b, seed=0):
    c1 = 0xCC9E2D51
    c2 = 0x1B873593
    h = seed
    n = len(b) // 4 * 4
    for i in range(0, n, 4):
        k = struct.unpack_from("<I", b, i)[0]
        k = (k * c1) & 0xFFFFFFFF
        k = ((k << 15) | (k >> 17)) & 0xFFFFFFFF
        k = (k * c2) & 0xFFFFFFFF
        h ^= k
        h = ((h << 13) | (h >> 19)) & 0xFFFFFFFF
        h = (h * 5 + 0xE6546B64) & 0xFFFFFFFF
    k = 0
    tail = b[n:]
    if len(tail) == 3:
        k ^= tail[2] << 16
    if len(tail) >= 2:
        k ^= tail[1] << 8
    if len(tail) >= 1:
        k ^= tail[0]
        k = (k * c1) & 0xFFFFFFFF
        k = ((k << 15) | (k >> 17)) & 0xFFFFFFFF
        k = (k * c2) & 0xFFFFFFFF
        h ^= k
    h ^= len(b)
    h ^= h >> 16
    h = (h * 0x85EBCA6B) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 0xC2B2AE35) & 0xFFFFFFFF
    h ^= h >> 16
    return h & 0xFFFFFFFF


P1 = 0x9E3779B1
P2 = 0x85EBCA77
P3 = 0xC2B2AE3D
P4 = 0x27D4EB2F
P5 = 0x165667B1


def rotl(x, r):
    return ((x << r) | (x >> (32 - r))) & 0xFFFFFFFF


def xxh32(b, seed=0):
    n = len(b)
    i = 0
    if n >= 16:
        v1 = (seed + P1 + P2) & 0xFFFFFFFF
        v2 = (seed + P2) & 0xFFFFFFFF
        v3 = seed
        v4 = (seed - P1) & 0xFFFFFFFF

        def rnd(acc, lane):
            acc = (acc + lane * P2) & 0xFFFFFFFF
            acc = rotl(acc, 13)
            return (acc * P1) & 0xFFFFFFFF

        while i <= n - 16:
            v1 = rnd(v1, struct.unpack_from("<I", b, i)[0]); i += 4
            v2 = rnd(v2, struct.unpack_from("<I", b, i)[0]); i += 4
            v3 = rnd(v3, struct.unpack_from("<I", b, i)[0]); i += 4
            v4 = rnd(v4, struct.unpack_from("<I", b, i)[0]); i += 4
        h = (rotl(v1, 1) + rotl(v2, 7) + rotl(v3, 12) + rotl(v4, 18)) & 0xFFFFFFFF
    else:
        h = (seed + P5) & 0xFFFFFFFF
    h = (h + n) & 0xFFFFFFFF
    while i <= n - 4:
        h = (h + struct.unpack_from("<I", b, i)[0] * P3) & 0xFFFFFFFF
        h = (rotl(h, 17) * P4) & 0xFFFFFFFF
        i += 4
    while i < n:
        h = (h + b[i] * P5) & 0xFFFFFFFF
        h = (rotl(h, 11) * P1) & 0xFFFFFFFF
        i += 1
    h ^= h >> 15
    h = (h * P2) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * P3) & 0xFFFFFFFF
    h ^= h >> 16
    return h & 0xFFFFFFFF


def xxh64(b, seed=0):
    P1_ = 0x9E3779B185EBCA87
    P2_ = 0xC2B2AE3D27D4EB4F
    P3_ = 0x165667B19E3779F9
    P4_ = 0x85EBCA77C2B2AE63
    P5_ = 0x27D4EB2F165667C5
    mask = 0xFFFFFFFFFFFFFFFF

    def rotl64(x, r):
        return ((x << r) | (x >> (64 - r))) & mask

    n = len(b)
    i = 0
    if n >= 32:
        v1 = (seed + P1_ + P2_) & mask
        v2 = (seed + P2_) & mask
        v3 = seed
        v4 = (seed - P1_) & mask

        def rnd(acc, lane):
            acc = (acc + lane * P2_) & mask
            acc = rotl64(acc, 31)
            return (acc * P1_) & mask

        while i <= n - 32:
            v1 = rnd(v1, struct.unpack_from("<Q", b, i)[0]); i += 8
            v2 = rnd(v2, struct.unpack_from("<Q", b, i)[0]); i += 8
            v3 = rnd(v3, struct.unpack_from("<Q", b, i)[0]); i += 8
            v4 = rnd(v4, struct.unpack_from("<Q", b, i)[0]); i += 8
        h = (rotl64(v1, 1) + rotl64(v2, 7) + rotl64(v3, 12) + rotl64(v4, 18)) & mask

        def merge(acc, val):
            val = (val * P2_) & mask
            val = rotl64(val, 31)
            val = (val * P1_) & mask
            acc ^= val
            acc = (acc * P1_ + P4_) & mask
            return acc

        h = merge(h, v1)
        h = merge(h, v2)
        h = merge(h, v3)
        h = merge(h, v4)
    else:
        h = (seed + P5_) & mask
    h = (h + n) & mask
    while i <= n - 8:
        k = struct.unpack_from("<Q", b, i)[0]
        k = (k * P2_) & mask
        k = rotl64(k, 31)
        k = (k * P1_) & mask
        h ^= k
        h = (rotl64(h, 27) * P1_ + P4_) & mask
        i += 8
    if i <= n - 4:
        h ^= (struct.unpack_from("<I", b, i)[0] * P1_) & mask
        h = (rotl64(h, 23) * P2_ + P3_) & mask
        i += 4
    while i < n:
        h ^= (b[i] * P5_) & mask
        h = (rotl64(h, 11) * P1_) & mask
        i += 1
    h ^= h >> 33
    h = (h * P2_) & mask
    h ^= h >> 29
    h = (h * P3_) & mask
    h ^= h >> 32
    return h & mask


CANDS = {
    "fnv1a32": fnv1a32,
    "fnv1_32": fnv1_32,
    "djb2": djb2,
    "djb2_xor": djb2_xor,
    "sdbm": sdbm,
    "jenkins": jenkins,
    "murmur3": murmur3_32,
    "xxh32": xxh32,
}

for name, fn in CANDS.items():
    ok = 0
    for key, expect in PAIRS:
        variants = [
            key.encode("utf-8"),
            key.encode("utf-16-le"),
            key.encode("utf-16-be"),
            key.encode("utf-8") + b"\0",
            key.encode("utf-16-le") + b"\0\0",
        ]
        if any(fn(v) == expect for v in variants):
            ok += 1
    print("%-10s match %d/%d" % (name, ok, len(PAIRS)))

# xxh64 取低 32 / 高 32
for which in ("low", "high"):
    ok = 0
    for key, expect in PAIRS:
        v = xxh64(key.encode("utf-8"))
        got = v & 0xFFFFFFFF if which == "low" else (v >> 32) & 0xFFFFFFFF
        if got == expect:
            ok += 1
    print("xxh64_%-5s match %d/%d" % (which, ok, len(PAIRS)))
