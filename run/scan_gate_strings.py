# -*- coding: utf-8 -*-
"""在 GameAssembly.dll 里静态找 Gate/协议相关字符串（只读，不碰运行进程）。

方法：mmap 后按关键前缀扫 ASCII 可打印串（>=6 字节），输出唯一串与所在偏移。
判据：命中的串若形如类名 / 消息名 / 字段名，说明该名字在二进制里明文可达。
用法：python scan_gate_strings.py <GameAssembly.dll> [keyword,...] [max]
"""
import re
import sys


def main():
    path = sys.argv[1]
    keys = (sys.argv[2] if len(sys.argv) > 2 else "Gate,Ecdh,Kcp,Cipher,Handshake").split(",")
    cap = int(sys.argv[3]) if len(sys.argv) > 3 else 120
    pat = re.compile(rb"[\x20-\x7e]{6,80}")
    # 只保留「像标识符」的串：字母数字下划线点，且至少含一个大写字母
    ident = re.compile(r"^[A-Za-z_][A-Za-z0-9_.<>`]{5,79}$")
    seen = set()
    hits = {k: 0 for k in keys}
    with open(path, "rb") as f:
        data = f.read()
    print("size=%d bytes" % len(data))
    for m in pat.finditer(data):
        s = m.group().decode("latin-1")
        if not ident.match(s):
            continue
        low = s.lower()
        k = None
        for kk in keys:
            if kk.lower() in low:
                k = kk
                break
        if k is None:
            continue
        if s in seen:
            continue
        seen.add(s)
        hits[k] += 1
        if hits[k] <= cap:
            print("%-10s off=%#x %s" % (k, m.start(), s))
    print("== unique per key: %r" % hits)


if __name__ == "__main__":
    main()
