# -*- coding: utf-8 -*-
"""读 metadata（v31 · Il2CppTypeDefinition=88B）取指定类的字段表与字段默认值。

用法：python k148_meta_fields.py [className] [nsName]
判据：打印字段名 + fieldIndex + dataIndex + 默认值 hex（前 64 字节）。
布局（实测反推，与 TDWorldCityTable / MMapEncrypter 两个类交叉验证）：
  +0 nameIndex · +4 namespaceIndex · +8 byvalTypeIndex · +12 byrefTypeIndex
  +16 declaringTypeIndex · +20 parentIndex · +24 elementTypeIndex · +28 flags
  +32 fieldStart · +36 methodStart · +40 eventStart · +44 propertyStart
  +48 nestedTypesStart · +52 interfacesStart · +56 vtableStart · +60 interfaceOffsetsStart
  +64 method_count · +66 property_count · +68 field_count · +70 event_count
  +72 nested_type_count · +74 vtable_count · +76 interfaces_count · +78 interface_offsets_count
  +80 bitfield · +84 token
"""
import os
import struct
import sys

RUN = os.path.dirname(os.path.abspath(__file__))
META = os.path.normpath(os.path.join(RUN, "..", "raw", "external", "global-metadata.decrypted.dat"))

type_name = sys.argv[1] if len(sys.argv) > 1 else "MMapEncrypter"
ns_name = sys.argv[2] if len(sys.argv) > 2 else "Azur.Core.MMap"
STRIDE = 88

with open(META, "rb") as fh:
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

soff = hdr["stringOffset"]
tdoff = hdr["typeDefinitionsOffset"]
fdoff = hdr["fieldsOffset"]
fdvoff = hdr["fieldDefaultValuesOffset"]
fdvsize = hdr["fieldDefaultValuesSize"]
fdpdata = hdr["fieldAndParameterDefaultValueDataOffset"]


def read_cstr(off):
    end = data.find(b"\x00", off)
    return data[off:end].decode("utf-8", errors="replace")


n_types = hdr["typeDefinitionsSize"] // STRIDE
found = None
for i in range(n_types):
    b = tdoff + i * STRIDE
    ni = struct.unpack_from("<i", data, b)[0]
    if ni <= 0 or ni >= hdr["stringSize"]:
        continue
    nm = read_cstr(soff + ni)
    if nm != type_name:
        continue
    nsi = struct.unpack_from("<i", data, b + 4)[0]
    ns = read_cstr(soff + nsi) if 0 <= nsi < hdr["stringSize"] else ""
    if ns == ns_name or ns_name == "*":
        found = i
        break

if found is None:
    print("TYPE_NOT_FOUND %s.%s" % (ns_name, type_name))
    raise SystemExit(1)

b = tdoff + found * STRIDE
field_start = struct.unpack_from("<i", data, b + 32)[0]
field_count = struct.unpack_from("<H", data, b + 68)[0]
method_count = struct.unpack_from("<H", data, b + 64)[0]
print("typeDef idx=%d ns=%s fieldStart=%d fieldCount=%d methodCount=%d" % (
    found, ns_name, field_start, field_count, method_count))

# 读 fieldDefaultValues 到 dict
fdv = {}
n_fdv = fdvsize // 12
for k in range(n_fdv):
    fb = fdvoff + k * 12
    fidx, tidx, didx = struct.unpack_from("<iii", data, fb)
    fdv[fidx] = (tidx, didx)

fields = []
for j in range(field_count):
    fb = fdoff + (field_start + j) * 12
    name_idx, type_idx, token = struct.unpack_from("<iii", data, fb)
    fname = read_cstr(soff + name_idx) if 0 <= name_idx < hdr["stringSize"] else "?"
    gidx = field_start + j
    fields.append((fname, gidx, type_idx, token))
    line = "  [%2d] %-28s globalIdx=%-7d typeIdx=%-7d token=0x%08X" % (j, fname, gidx, type_idx, token & 0xFFFFFFFF)
    if gidx in fdv:
        tidx, didx = fdv[gidx]
        dbase = fdpdata + didx
        raw = data[dbase:dbase + 64]
        line += "  DEFAULT(type=%d,data=%d) %s" % (tidx, didx, raw.hex())
    print(line)
