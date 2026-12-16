# -*- coding: utf-8 -*-
"""k178_vstring.py —— 直接读 vstring 文件里的字符串（key → string）。

依据（全部实读 + 反编译支撑）：
  · sgxxa7se87k97fk2wumbma.r（129,547,005 B）= vstring 容器（m_Streams[1]/[2] 两条流指向它）
  · 容器 = [8 B 前缀][4112 B AES-CBC/PKCS7 → 4096 B keys][@4120 起 XOR]（与 table_data 同格式）
  · content 头 24 B（VStringHashWR 文件态头，u32 LE）：
        totalBytes / startPosition=4120 / offsetStartPosition / hashStartPosition / bucketsCount / stringsCount
    实读：30451624 / 4120 / 4144 / 6701420 / 1674319 / 1631807
  · offset 表起 4144，1,674,319 项 × 4 B（= bucketsCount）；表项 = 字符串在 content 内的偏移
  · 字符串 = [u32 len][bytes]（VStringWR.StringLengthSize = 4；尾部实测 `...700175` + 22 00 00 00）
  · 表里 VString 列存的是 key（int）；key < bucketsCount，可当索引直查

用法：
  py-run workspace:azupro/raw/azupro/run/k178_vstring.py --key 1478723
  py-run workspace:azupro/raw/azupro/run/k178_vstring.py --key 884487,1478723,547036
  py-run workspace:azupro/raw/azupro/run/k178_vstring.py --head 20            # 头 20 项（key 0..19）
  py-run workspace:azupro/raw/azupro/run/k178_vstring.py --find Gakuen          # 在字符串区按子串找（慢，只扫尾部 N MB）

判据：--head 的前若干项应为可读文本；--key 命中时打 key/offset/len/文本。
边界：只读源文件。
"""
import os
import struct
import sys

from Crypto.Cipher import AES

FILE = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\raw_base_package\sgxxa7se87k97fk2wumbma.r"
KEY = bytes.fromhex("c622794f63860f3c6e18132e2f08892aff235ae89110595c1f1e3092c81cf297")
IV = bytes.fromhex("9774562a1898c9f71b4a3a0af29edfeb")
BASE = 4120

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


class VStr(object):
    def __init__(self, path=FILE):
        self.f = open(path, "rb")
        self.f.seek(0, 2)
        self.size = self.f.tell()
        head = self.raw(0, 4120 + 4096)
        ct = head[8:8 + 4112]
        pt = AES.new(KEY, AES.MODE_CBC, IV).decrypt(ct)
        pad = pt[-1]
        if not (1 <= pad <= 16 and pt[-pad:] == bytes([pad]) * pad):
            raise RuntimeError("AES pad invalid: %d" % pad)
        self.keys = pt[:4096]
        hdr = self.dec(0, 24)
        (self.total_bytes, self.start_pos, self.off_pos,
         self.hash_pos, self.buckets, self.strings_count) = struct.unpack("<6I", hdr)
        self.content_len = self.size - BASE

    def raw(self, off, n):
        self.f.seek(off)
        return self.f.read(n)

    def dec(self, coff, n):
        """content 内偏移 coff 起 n 字节（逐字节独立 XOR，可按需解）。"""
        data = self.raw(BASE + coff, n)
        out = bytearray(data)
        keys = self.keys
        for i in range(n):
            p = BASE + coff + i
            out[i] = data[i] ^ keys[(p + keys[(p >> 12) & 0xFF]) & 0xFFF]
        return bytes(out)

    # 运行时实读（k179 · 2026-12-05 02:5x，VStringCenter.m_Instance → m_GlobalPool → stringWR）：
    #   VStringWR: totalBytes=99,091,261 / startPosition=30,451,648 / offsetStartPosition=30,451,668
    #               stringsStartPosition=37,000,272 / stringsCount=1,631,807
    #   ⇒ offset 表 @文件 30,451,668；表项 = **文件绝对偏移**（实读 key=1478723 → 119,209,641）
    # 2026-12-09 23:3x 判例：真值 = 30,451,668（实例值 + 文件绝对偏移语义）。
    # 曾误判为 30,455,764（文件 30,455,744 起另有一个 6×u32 结构，同名字段 = 30,455,764）——
    # 用 30,455,764 读 key 1,478,723 得 len=34 的另一串；用 30,451,668 得 '187.6#0#189.6'（13 B，
    # 与游戏内实测位置一致）。⇒ 30,451,668 正确；文件头那个结构是另一件事（含义未定）。
    OFF_TABLE_FILE = 30451668

    def offset_of(self, key):
        return struct.unpack("<I", self.dec(self.OFF_TABLE_FILE - BASE + key * 4, 4))[0]

    def string_at(self, off):
        """表项值 = 文件绝对偏移 → content 内 = off - 4120。"""
        c = off - BASE if off > BASE else off
        if not (0 <= c < self.content_len - 8):
            return ("OFF_RANGE", off, None)
        ln = struct.unpack("<I", self.dec(c, 4))[0]
        if not (0 <= ln <= 8192):
            return ("BAD_LEN", off, ln)
        b = self.dec(c + 4, ln)
        try:
            s = b.decode("utf-8")
        except Exception:
            return ("BAD_UTF8", off, b[:40])
        return ("OK", off, s)

    def get(self, key):
        o = self.offset_of(key)
        st, c, s = self.string_at(o)
        return (st, o, s)


def main(argv):
    v = VStr()
    print("file=%s size=%d" % (os.path.basename(FILE), v.size))
    print("hdr: totalBytes=%d start=%d offPos=%d hashPos=%d buckets=%d stringsCount=%d"
          % (v.total_bytes, v.start_pos, v.off_pos, v.hash_pos, v.buckets, v.strings_count))
    if "--head" in argv:
        n = int(argv[argv.index("--head") + 1])
        for k in range(n):
            r = v.get(k)
            print("  key=%-8d %s" % (k, r))
        return 0
    if "--key" in argv:
        ks = argv[argv.index("--key") + 1]
        for part in ks.split(","):
            k = int(part.strip())
            r = v.get(k)
            print("key=%-10d %s" % (k, r))
        return 0
    if "--u32" in argv:
        offs = argv[argv.index("--u32") + 1]
        for part in offs.split(","):
            o = int(part.strip())
            if o < 0:
                o += v.content_len
            print("content@%-12d u32=%d (hex %08x)" % (o, struct.unpack("<I", v.dec(o, 4))[0],
                                                       struct.unpack("<I", v.dec(o, 4))[0]))
        return 0
    if "--find" in argv:
        needle = argv[argv.index("--find") + 1].encode("utf-8")
        # 只扫字符串区（从 offPos+? 到末尾不现实）→ 扫文件尾部 40 MB
        span = 40 << 20
        start = max(0, v.content_len - span)
        step = 1 << 20
        hits = 0
        p = start
        while p < v.content_len:
            n = min(step, v.content_len - p)
            buf = v.dec(p, n)
            i = buf.find(needle)
            while i >= 0:
                hits += 1
                a = max(0, i - 40)
                b = min(len(buf), i + 80)
                print("  @content%-10d %r" % (p + i, buf[a:b]))
                i = buf.find(needle, i + 1)
                if hits > 30:
                    break
            p += n
            if hits > 30:
                break
        print("find(%r) hits=%d" % (needle, hits))
        return 0
    print("usage: --head N | --key k1,k2 | --find substr")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
