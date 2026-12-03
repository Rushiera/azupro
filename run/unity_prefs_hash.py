# -*- coding: utf-8 -*-
"""只读：尝试匹配 Unity PlayerPrefs 的 key 哈希（registry 后缀 _h<十进制>）。"""
import hashlib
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


def fnv1a(s):
    h = 0x811C9DC5
    for c in s.encode("utf-8"):
        h ^= c
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


def fnv1(s):
    h = 0x811C9DC5
    for c in s.encode("utf-8"):
        h = (h * 0x01000193) & 0xFFFFFFFF
        h ^= c
    return h


def djb2(s):
    h = 5381
    for c in s.encode("utf-8"):
        h = ((h * 33) + c) & 0xFFFFFFFF
    return h


def crc32(s):
    return zlib.crc32(s.encode("utf-8")) & 0xFFFFFFFF


def md5_le(s):
    d = hashlib.md5(s.encode("utf-8")).digest()
    return struct.unpack("<I", d[:4])[0]


def md5_be(s):
    d = hashlib.md5(s.encode("utf-8")).digest()
    return struct.unpack(">I", d[:4])[0]


def sha1_le(s):
    d = hashlib.sha1(s.encode("utf-8")).digest()
    return struct.unpack("<I", d[:4])[0]


CANDS = {
    "fnv1a": fnv1a,
    "fnv1": fnv1,
    "djb2": djb2,
    "crc32": crc32,
    "md5_le": md5_le,
    "md5_be": md5_be,
    "sha1_le": sha1_le,
}

for name, fn in CANDS.items():
    ok = 0
    for key, expect in PAIRS:
        for variant in (key, key + "\0"):
            if fn(variant) == expect:
                ok += 1
                break
    print("%-8s match %d/%d" % (name, ok, len(PAIRS)))
