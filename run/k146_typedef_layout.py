# -*- coding: utf-8 -*-
"""诊断 Il2CppTypeDefinition 布局：打印 typeDef[1] 与 typeDef[19524]/[49086] 的原始字节与候选字段。"""
import os
import struct

RUN = os.path.dirname(os.path.abspath(__file__))
META = os.path.normpath(os.path.join(RUN, "..", "raw", "external", "global-metadata.decrypted.dat"))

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


def read_cstr(off):
    end = data.find(b"\x00", off)
    return data[off:end].decode("utf-8", errors="replace")


base0 = hdr["typeDefinitionsOffset"]
for stride in (96, 92):
    print("=== stride=%d ===" % stride)
    for idx in (0, 1, 2, 19524, 49086, 49085):
        b = base0 + idx * stride
        raw = data[b:b + stride]
        ni = struct.unpack_from("<i", raw, 0)[0]
        nsi = struct.unpack_from("<i", raw, 4)[0]
        print("  [%d] name=%r ns=%r" % (idx, read_cstr(hdr["stringOffset"] + ni), read_cstr(hdr["stringOffset"] + nsi)))
        print("      hex=%s" % raw.hex())

print("=== typeDef[1] 候选字段扫描（96B）===")
b = base0 + 1 * 96
raw = data[b:b + 96]
for off in range(0, 92, 4):
    v = struct.unpack_from("<i", raw, off)[0]
    u = struct.unpack_from("<I", raw, off)[0]
    print("  +%02d int32=%d (0x%X)" % (off, v, u))
for off in (68, 70, 72, 74, 76, 78, 80, 82):
    v = struct.unpack_from("<H", raw, off)[0]
    print("  +%02d u16=%d" % (off, v))
