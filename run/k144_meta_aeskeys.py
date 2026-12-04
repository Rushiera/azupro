# -*- coding: utf-8 -*-
"""从 global-metadata.decrypted.dat 读 MMapEncrypter.s_AesKey / s_AesIv 的默认值。

用法：python k144_meta_aeskeys.py [meta] [typeName] [nsName] [field1,field2,...]
默认：meta=raw/external/global-metadata.decrypted.dat · type=MMapEncrypter · ns=Azur.Core.MMap · fields=s_AesKey,s_AesIv
判据：输出两个字段的 hex（s_AesKey 32 B / s_AesIv 16 B），并打印 typeDef 索引与 fieldIndex 供复核。
"""
import os
import sys
import struct

RUN = os.path.dirname(os.path.abspath(__file__))
DEFAULT_META = os.path.normpath(os.path.join(RUN, "..", "raw", "external", "global-metadata.decrypted.dat"))

meta = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_META
type_name = sys.argv[2] if len(sys.argv) > 2 else "MMapEncrypter"
ns_name = sys.argv[3] if len(sys.argv) > 3 else "Azur.Core.MMap"
want_fields = (sys.argv[4] if len(sys.argv) > 4 else "s_AesKey,s_AesIv").split(",")

with open(meta, "rb") as fh:
    data = fh.read()

hdr = {}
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
for i, n in enumerate(names):
    hdr[n] = struct.unpack_from("<i", data, i * 4)[0]

print("sanity=0x%08X version=%d" % (hdr["sanity"] & 0xFFFFFFFF, hdr["version"]))
print("typeDefs @0x%X size=%d (n=%d)" % (hdr["typeDefinitionsOffset"], hdr["typeDefinitionsSize"], hdr["typeDefinitionsSize"] // 92))
print("fields    @0x%X size=%d (n=%d)" % (hdr["fieldsOffset"], hdr["fieldsSize"], hdr["fieldsSize"] // 12))
print("fdv       @0x%X size=%d (n=%d)" % (hdr["fieldDefaultValuesOffset"], hdr["fieldDefaultValuesSize"], hdr["fieldDefaultValuesSize"] // 12))
print("fdpData   @0x%X size=%d" % (hdr["fieldAndParameterDefaultValueDataOffset"], hdr["fieldAndParameterDefaultValueDataSize"]))


def read_cstr(off):
    end = data.find(b"\x00", off)
    if end < 0:
        end = off + 256
    return data[off:end].decode("utf-8", errors="replace")


def type_name_at(idx):
    base = hdr["typeDefinitionsOffset"] + idx * 92
    name_idx = struct.unpack_from("<i", data, base)[0]
    ns_idx = struct.unpack_from("<i", data, base + 4)[0]
    return read_cstr(hdr["stringOffset"] + name_idx), read_cstr(hdr["stringOffset"] + ns_idx)


found = None
n_types = hdr["typeDefinitionsSize"] // 92
for i in range(n_types):
    nm, ns = type_name_at(i)
    if nm == type_name and ns == ns_name:
        found = i
        break

if found is None:
    print("TYPE_NOT_FOUND %s.%s" % (ns_name, type_name))
    raise SystemExit(1)

base = hdr["typeDefinitionsOffset"] + found * 92
field_start = struct.unpack_from("<i", data, base + 36)[0]
field_count = struct.unpack_from("<H", data, base + 72)[0]
print("typeDef idx=%d fieldStart=%d fieldCount=%d" % (found, field_start, field_count))

# 读全部字段名
fields = []
for j in range(field_count):
    fb = hdr["fieldsOffset"] + (field_start + j) * 12
    name_idx = struct.unpack_from("<i", data, fb)[0]
    fields.append(read_cstr(hdr["stringOffset"] + name_idx))
print("fields: %s" % ", ".join(fields))

# fieldDefaultValues 索引
fdv = {}
n_fdv = hdr["fieldDefaultValuesSize"] // 12
for k in range(n_fdv):
    fb = hdr["fieldDefaultValuesOffset"] + k * 12
    fidx, tidx, didx = struct.unpack_from("<iii", data, fb)
    fdv[fidx] = (tidx, didx)

for wf in want_fields:
    if wf not in fields:
        print("FIELD_NOT_FOUND %s" % wf)
        continue
    j = fields.index(wf)
    gidx = field_start + j
    if gidx not in fdv:
        print("%s globalFieldIdx=%d NO_DEFAULT_VALUE" % (wf, gidx))
        continue
    tidx, didx = fdv[gidx]
    dbase = hdr["fieldAndParameterDefaultValueDataOffset"] + didx
    # Il2CppType: typeIndex -> 读 type 的 data 长度：数组类型需要读元素数
    # 简单做法：打印 data 区前 64 字节 + 常见长度切片
    raw = data[dbase:dbase + 64]
    print("%s globalFieldIdx=%d typeIndex=%d dataIndex=%d data@0x%X" % (wf, gidx, tidx, didx, dbase))
    print("  raw64 = %s" % raw.hex())
