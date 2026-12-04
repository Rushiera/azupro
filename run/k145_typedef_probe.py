# -*- coding: utf-8 -*-
"""探测 global-metadata.decrypted.dat 的 Il2CppTypeDefinition 步长并打印前若干类名。"""
import os
import struct
import sys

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

size = hdr["typeDefinitionsSize"]
print("typeDefinitionsSize=%d" % size)
for stride in (88, 92, 96, 100, 104):
    if size % stride == 0:
        print("  stride %d -> n=%d" % (stride, size // stride))


def read_cstr(off):
    end = data.find(b"\x00", off)
    return data[off:end].decode("utf-8", errors="replace")


for stride in (96, 92):
    print("=== stride=%d first 8 typeDefs ===" % stride)
    base0 = hdr["typeDefinitionsOffset"]
    for i in range(8):
        b = base0 + i * stride
        ni = struct.unpack_from("<i", data, b)[0]
        nsi = struct.unpack_from("<i", data, b + 4)[0]
        fs = struct.unpack_from("<i", data, b + 36)[0]
        fc = struct.unpack_from("<H", data, b + 72)[0]
        print("  [%d] name=%r ns=%r fieldStart=%d fieldCount=%d" % (
            i, read_cstr(hdr["stringOffset"] + ni), read_cstr(hdr["stringOffset"] + nsi), fs, fc))
