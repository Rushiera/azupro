# -*- coding: utf-8 -*-
"""读 MMapEncrypter 的 key 材料（todo #102 前置）。

两条路：
  A) statics MMapEncrypter -> s_AesKey(32B) / s_AesIv(16B)   （解文件头的 AES key）
  B) m_Streams[3].m_WR(+0x28) -> +0x18 (MMapEncrypter) -> +0x10 m_EncryptKeys / +0x18 m_ExpandeEncryptKeys
输出：run/mmap_keys.json（hex），供 k150_decrypt.py 使用。

用法：py-run workspace:azupro/raw/azupro/run/k149_expandkeys.py
判据：s_AesKey 32 B / s_AesIv 16 B / m_EncryptKeys 4096 B / m_ExpandeEncryptKeys 8192 B（= m_EncryptKeys×2）。
"""
import json
import os
import re
import sys
import urllib.request

AGENT = "http://127.0.0.1:18781/cmd"
PEEK_MAX = 128
RUN = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(RUN, "mmap_keys.json")


def cmd_raw(**kw):
    req = urllib.request.Request(AGENT, data=json.dumps(kw).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "replace")


def cmd(**kw):
    txt = cmd_raw(**kw)
    try:
        return json.loads(txt)
    except Exception:
        return {"ok": False, "raw": txt}


def peek(addr, n):
    n = min(int(n), PEEK_MAX)
    r = cmd(cmd="peek", addr=hex(addr), len=n)
    hx = r.get("hex")
    if not hx:
        m = re.search(r'"hex":"([0-9a-fA-F]*)"', r.get("raw", ""))
        hx = m.group(1) if m else ""
    if not hx:
        raise RuntimeError("peek fail 0x%x: %s" % (addr, str(r)[:160]))
    return bytes.fromhex(hx)


def u32(b, off):
    return int.from_bytes(b[off:off + 4], "little")


def u64(b, off):
    return int.from_bytes(b[off:off + 8], "little")


def plausible(p):
    return 0x10000 <= p < 0x7FFFFFFFFFFF


def read_array(addr, want=None):
    """读托管数组（byte[]）内容：+0x18 length，+0x20 数据。"""
    if not plausible(addr) or addr % 8 != 0:
        raise RuntimeError("数组指针不合法 0x%x" % addr)
    h = peek(addr, 0x20)
    ln = u32(h, 0x18)
    if want is not None and ln != want:
        print("  !! 长度不符：读 %d，期望 %d" % (ln, want))
    if ln <= 0 or ln > 65536:
        raise RuntimeError("数组长度不合理 %d" % ln)
    buf = b""
    off = 0
    while off < ln:
        n = min(PEEK_MAX, ln - off)
        buf += peek(addr + 0x20 + off, n)
        off += n
    return buf


def statics_ptr(ns, name, field):
    r = cmd(cmd="statics", ns=ns, name=name)
    st = r.get("statics") or {}
    if st.get(field):
        return int(st[field], 16), r
    raw = r.get("raw", "")
    m = re.search(r'"%s":"(0x[0-9a-fA-F]+)"' % field, raw)
    if m:
        return int(m.group(1), 16), r
    return None, r


def main():
    out = {}

    # A) s_AesKey / s_AesIv
    for fld, want in (("s_AesKey", 32), ("s_AesIv", 16)):
        p, r = statics_ptr("Azur.Core.MMap", "MMapEncrypter", fld)
        if p is None:
            print("!! statics 未取到 %s；raw=%s" % (fld, r.get("raw", "")[:200]))
            continue
        print("%s ptr=0x%x" % (fld, p))
        try:
            b = read_array(p, want)
            out[fld] = b.hex()
            print("  %s = %s" % (fld, b.hex()))
        except Exception as e:
            print("  !! %s 读取失败: %s" % (fld, e))

    # B) m_Streams[3] -> m_WR -> MMapEncrypter
    ms, r = statics_ptr("Azur.Core.MMap", "MemoryMapHelper", "m_Streams")
    if ms is None:
        print("!! statics 未取到 m_Streams")
    else:
        head = peek(ms, 0x20)
        items = u64(head, 0x10)
        size = u32(head, 0x18)
        print("m_Streams=0x%x items=0x%x size=%d" % (ms, items, size))
        arr = peek(items, 0x20 + max(size, 1) * 8)
        idx = 3 if size >= 4 else size - 1
        stream = u64(arr, 0x20 + idx * 8)
        print("stream[%d] = 0x%x" % (idx, stream))
        ob = peek(stream, 0x48)
        print("stream klass=0x%x  m_File(+0x10)=0x%x  m_Stream(+0x18)=0x%x  m_Buffer(+0x20)=0x%x"
              % (u64(ob, 0), u64(ob, 0x10), u64(ob, 0x18), u64(ob, 0x20)))
        print("m_MemoryStream(+0x30)=0x%x  contentStart(+0x40)=%d  m_ReadFromMemory(+0x44)=%d"
              % (u64(ob, 0x30), u32(ob, 0x40), ob[0x44]))
        ms2 = u64(ob, 0x30)
        if plausible(ms2) and ms2 % 8 == 0:
            mb = peek(ms2, 0x40)
            bufptr = u64(mb, 0x10)
            origin = u32(mb, 0x18)
            pos = u32(mb, 0x1C)
            length = u32(mb, 0x20)
            cap = u32(mb, 0x24)
            print("  MemoryStream klass=0x%x _buffer=0x%x _origin=%d _position=%d _length=%d _capacity=%d"
                  % (u64(mb, 0), bufptr, origin, pos, length, cap))
            if plausible(bufptr) and bufptr % 8 == 0 and 0 < length <= 1 << 28:
                try:
                    data = read_array(bufptr)
                    print("  MemoryStream buffer len=%d head=%s" % (len(data), data[:32].hex()))
                    seg = data[origin:origin + min(length, 4096)]
                    out["memoryStream_plain"] = seg.hex()
                    out["memoryStream_origin"] = origin
                    out["memoryStream_length"] = length
                    print("  PLAIN[origin=%d len=%d] head=%s" % (origin, min(length, 4096), seg[:64].hex()))
                except Exception as e:
                    print("  !! buffer 读取失败: %s" % e)
        wr = u64(ob, 0x28)
        print("m_WR(+0x28) = 0x%x" % wr)
        if plausible(wr) and wr % 8 == 0:
            wrb = peek(wr, 0x28)
            # PrivImpl ctor：a1+0x18 = MMapBuffer；a1+0x10 = 内部类 v4；v4+0x18 = MMapEncrypter
            buf = u64(wrb, 0x18)
            v4 = u64(wrb, 0x10)
            print("PrivImpl(+0x18)=0x%x (MMapBuffer)  PrivImpl(+0x10)=0x%x (v4)" % (buf, v4))
            enc = 0
            if plausible(v4) and v4 % 8 == 0:
                v4b = peek(v4, 0x28)
                enc = u64(v4b, 0x18)
            print("MMapEncrypter = 0x%x" % enc)
            if plausible(enc) and enc % 8 == 0:
                eb = peek(enc, 0x28)
                print("MMapEncrypter klass=0x%x" % u64(eb, 0))
                for off, fld, want in ((0x10, "m_EncryptKeys", 4096), (0x18, "m_ExpandeEncryptKeys", 8192)):
                    p = u64(eb, off)
                    print("  %s(+0x%x) = 0x%x" % (fld, off, p))
                    if plausible(p) and p % 8 == 0:
                        try:
                            b = read_array(p, want)
                            out[fld] = b.hex()
                            print("    len=%d head=%s" % (len(b), b[:16].hex()))
                        except Exception as e:
                            print("    !! 读取失败: %s" % e)

    if out:
        with open(OUT, "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=1)
        print("WROTE %s keys=%s" % (OUT, list(out)))
    else:
        print("NO_KEYS")


if __name__ == "__main__":
    main()
