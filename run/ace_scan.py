# -*- coding: utf-8 -*-
"""ACE 只读字符串取证（ASCII 安全输出）。
用法：python ace_scan.py <file> [...]
"""
import re
import sys

ASCII_WORD = re.compile(rb"[\x20-\x7e]{4,}")
DLLNAME = re.compile(rb"^[A-Za-z0-9_\-\.]{2,40}\.(?:dll|DLL)$")

KEYWORDS_A = [
    b"version.dll", b"dwmapi", b"winmm", b"winhttp", b"opengl32", b"d3d9", b"d3d11",
    b"dxgi", b"dinput8", b"xinput", b"dsound", b"dbghelp", b"hid.dll", b"crypt32",
    b"bcrypt", b"hijack", b"inject", b"module", b"blacklist", b"whitelist",
    b"signature", b"signed", b"LoadLibrary", b"Ldr", b"EnumProcessModules",
    b"Module32", b"CreateToolhelp32Snapshot",
]
KEYWORDS_W = ["非法劫持", "劫持", "非法模块", "游戏安全系统", "检测到", "请删除", "安全系统", "外挂", "作弊"]


def safe(s):
    return s.encode("ascii", "replace").decode("ascii")


def scan(path):
    try:
        data = open(path, "rb").read()
    except Exception as e:
        print("== %s ERR %s" % (path, e))
        return
    print("\n===== %s (%d B) =====" % (path, len(data)))

    names = set()
    for m in ASCII_WORD.finditer(data):
        w = m.group(0)
        if DLLNAME.match(w):
            names.add(w.decode("ascii", "replace").lower())
    print("--- [1] dll name candidates (%d) ---" % len(names))
    for n in sorted(names):
        print("   ", n)

    print("--- [2] keyword hits ---")
    for kw in KEYWORDS_A:
        cnt = data.count(kw)
        if cnt:
            i = data.find(kw)
            ctx = safe(data[max(0, i - 48):i + 96].decode("latin-1", "replace").replace("\x00", "."))
            print("   a %-30s x%-4d off=%#x  %s" % (safe(repr(kw)), cnt, i, ctx[:110]))
    for kw in KEYWORDS_W:
        for label, enc in (("u8", kw.encode("utf-8")), ("u16", kw.encode("utf-16le"))):
            cnt = data.count(enc)
            if cnt:
                i = data.find(enc)
                try:
                    ctx = data[max(0, i - 64):i + 128].decode("utf-16le" if label == "u16" else "utf-8", "replace")
                except Exception:
                    ctx = ""
                print("   w %-10s %s x%-4d off=%#x  %s" % (label, kw, cnt, i, safe(ctx[:110].replace("\n", " "))))

    print("--- [3] codes ---")
    for pat in (b"1051", b"155103"):
        cnt = data.count(pat)
        if cnt:
            i = data.find(pat)
            ctx = safe(data[max(0, i - 64):i + 64].decode("latin-1", "replace"))
            print("   %-10s x%-4d off=%#x  %s" % (pat.decode(), cnt, i, ctx[:110]))


if __name__ == "__main__":
    for p in sys.argv[1:]:
        scan(p)
