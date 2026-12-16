# -*- coding: utf-8 -*-
"""k151：#102 离线刀 —— 从 metadata 取 <PrivateImplementationDetails> 的静态数组，
按 32/16 字节组合尝试 AES-CBC/PKCS7 解 MMap 容器头（4112 B），再用解出的 key
做 XOR 解码验证（表头应为可读名）。

用法：py-run workspace:azupro/raw/azupro/run/k151_mmap_keys_try.py
判据：① PKCS7 padding 合法；② 解出的 4096 B key 应用到 @4120 后出现可读 ASCII。
"""
import os
import struct
import sys

RUN = os.path.dirname(os.path.abspath(__file__))
META = os.path.normpath(os.path.join(RUN, "..", "raw", "external", "global-metadata.decrypted.dat"))
TARGET = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\.res\raw_streaming_package\BundleFiles\btcfsjbn698b2kvzuoww9w.r"
STRIDE = 88

from Crypto.Cipher import AES


def main():
    data = open(META, "rb").read()
    names = [
        "sanity", "version",
        "stringLiteralOffset", "stringLiteralSize", "stringLiteralDataOffset", "stringLiteralDataSize",
        "stringOffset", "stringSize",
        "eventsOffset", "eventsSize", "propertiesOffset", "propertiesSize",
        "methodsOffset", "methodsSize",
        "parameterDefaultValuesOffset", "parameterDefaultValuesSize",
        "fieldDefaultValuesOffset", "fieldDefaultValuesSize",
        "fieldAndParameterDefaultValueDataOffset", "fieldAndParameterDefaultValueDataSize",
        "fieldMarshaledSizesOffset", "fieldMarshaledSizesSize",
        "parametersOffset", "parametersSize", "fieldsOffset", "fieldsSize",
        "genericParametersOffset", "genericParametersSize",
        "genericParameterConstraintsOffset", "genericParameterConstraintsSize",
        "genericContainersOffset", "genericContainersSize",
        "nestedTypesOffset", "nestedTypesSize", "interfacesOffset", "interfacesSize",
        "vtableMethodsOffset", "vtableMethodsSize", "interfaceOffsetsOffset", "interfaceOffsetsSize",
        "typeDefinitionsOffset", "typeDefinitionsSize",
        "imagesOffset", "imagesSize", "assembliesOffset", "assembliesSize",
        "fieldRefsOffset", "fieldRefsSize",
    ]
    hdr = {n: struct.unpack_from("<i", data, i * 4)[0] for i, n in enumerate(names)}
    soff = hdr["stringOffset"]
    tdoff = hdr["typeDefinitionsOffset"]
    fdoff = hdr["fieldsOffset"]
    fdvoff = hdr["fieldDefaultValuesOffset"]
    fdvsize = hdr["fieldDefaultValuesSize"]
    fdpdata = hdr["fieldAndParameterDefaultValueDataOffset"]
    fdpdsize = hdr["fieldAndParameterDefaultValueDataSize"]

    def cstr(off):
        end = data.find(b"\x00", off)
        return data[off:end].decode("utf-8", "replace")

    # find <PrivateImplementationDetails>
    tid = -1
    for i in range(hdr["typeDefinitionsSize"] // STRIDE):
        b = tdoff + i * STRIDE
        ni = struct.unpack_from("<i", data, b)[0]
        if ni <= 0 or ni >= hdr["stringSize"]:
            continue
        if cstr(soff + ni) == "<PrivateImplementationDetails>":
            tid = i
            break
    if tid < 0:
        print("TYPE_NOT_FOUND")
        return 2
    b = tdoff + tid * STRIDE
    field_start = struct.unpack_from("<i", data, b + 32)[0]
    field_count = struct.unpack_from("<H", data, b + 68)[0]

    fdv = {}
    for k in range(fdvsize // 12):
        fb = fdvoff + k * 12
        fidx, tidx, didx = struct.unpack_from("<iii", data, fb)
        fdv[fidx] = (tidx, didx)

    fields = []
    for j in range(field_count):
        fb = fdoff + (field_start + j) * 12
        name_idx, type_idx, token = struct.unpack_from("<iii", data, fb)
        fname = cstr(soff + name_idx)
        gidx = field_start + j
        if gidx in fdv:
            fields.append((fname, fdv[gidx][1], fdv[gidx][0]))

    # data length = next dataIndex - this (dedup by dataIndex)
    fields.sort(key=lambda x: x[1])
    uniq = []
    for i, (nm, didx, tidx) in enumerate(fields):
        end = fields[i + 1][1] if i + 1 < len(fields) else fdpdsize
        ln = end - didx
        uniq.append((nm, didx, ln, tidx))

    keys, ivs = [], []
    for nm, didx, ln, tidx in uniq:
        blob = data[fdpdata + didx:fdpdata + didx + ln]
        if ln == 32:
            keys.append((nm, blob))
        elif ln == 16:
            ivs.append((nm, blob))

    print("fields=%d  key32=%d  iv16=%d  dataSize=%d" % (field_count, len(keys), len(ivs), fdpdsize))
    for nm, blob in keys:
        print("  K %s %s" % (blob.hex(), nm[:16]))
    for nm, blob in ivs:
        print("  IV %s %s" % (blob.hex(), nm[:16]))

    raw = open(TARGET, "rb").read(4128)
    print("head16=%s" % raw[:16].hex())

    hits = []
    for ko, (kn, kb) in enumerate(keys):
        for io, (ivn, ivb) in enumerate(ivs):
            for off in (0, 4, 8, 12, 16):
                ct = raw[off:off + 4112]
                if len(ct) != 4112:
                    continue
                try:
                    pt = AES.new(kb, AES.MODE_CBC, ivb).decrypt(ct)
                except Exception:
                    continue
                pad = pt[-1]
                if not (1 <= pad <= 16):
                    continue
                if pt[-pad:] != bytes([pad]) * pad:
                    continue
                hits.append((off, ko, io, pt))
                print("PAD_OK off=%d key=%d iv=%d  pt0=%s" % (off, ko, io, pt[:32].hex()))

    print("hits=%d" % len(hits))
    best = None
    for off, ko, io, pt in hits:
        # test XOR decode at @4120 with both absolute and relative position
        key = pt[:4096]
        seg = raw[0:]  # need 4120 + more
        raw2 = open(TARGET, "rb").read(4120 + 512)
        for base_tag, base in (("abs", 4120), ("rel", 0)):
            out = bytearray(raw2[4120:4120 + 512])
            for i in range(len(out)):
                p = base + i
                out[i] ^= key[(p + key[(p >> 12) & 0xFF]) & 0xFFF]
            printable = sum(1 for c in out if 32 <= c < 127)
            if printable > 40:
                print("XOR_OK off=%d key=%d iv=%d base=%s printable=%d head=%s"
                      % (off, ko, io, base_tag, printable, bytes(out[:64]).hex()))
                print("ASCII:", bytes(out[:96]).decode("latin-1"))
                best = (off, ko, io, base_tag, bytes(out[:64]))
    if not best:
        print("NO_XOR_READABLE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
