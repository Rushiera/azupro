# -*- coding: utf-8 -*-
"""在 metadata 的 typeDefinitions 区定位指定类名的 typeDef 起点，反推 stride 与字段偏移。

用法：python k147_find_typedef.py [className] [stride]
判据：命中处 nameIndex 指向的字符串 == className；再打印该处 96 字节的 int32/u16 布局。
"""
import os
import struct
import sys

RUN = os.path.dirname(os.path.abspath(__file__))
META = os.path.normpath(os.path.join(RUN, "..", "raw", "external", "global-metadata.decrypted.dat"))

target = sys.argv[1] if len(sys.argv) > 1 else "MMapEncrypter"
stride = int(sys.argv[2]) if len(sys.argv) > 2 else 96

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
tdsize = hdr["typeDefinitionsSize"]

needle = target.encode("utf-8") + b"\x00"
pos = data.find(needle, soff, soff + hdr["stringSize"])
if pos < 0:
    print("STR_NOT_FOUND %s" % target)
    raise SystemExit(1)
name_index = pos - soff
print("string %r @0x%X nameIndex=0x%X" % (target, pos, name_index))

pat = struct.pack("<i", name_index)
hits = []
start = tdoff
while True:
    p = data.find(pat, start, tdoff + tdsize)
    if p < 0:
        break
    hits.append(p)
    start = p + 4
print("typeDefs 区命中 %d 处（stride=%d 时对齐检查）：" % (len(hits), stride))
for p in hits[:10]:
    rel = p - tdoff
    aligned = (rel % stride == 0)
    print("  @0x%X rel=%d (0x%X) aligned=%s" % (p, rel, rel, aligned))
    if aligned:
        raw = data[p:p + 96]
        ints = struct.unpack_from("<24i", raw, 0)
        print("    int32: " + " ".join("%d" % v for v in ints))
        u16s = struct.unpack_from("<16H", raw, 64)
        print("    u16@64: " + " ".join("%d" % v for v in u16s))
        # 读父类 / fieldStart 候选
        for off in (36, 40):
            print("    +%d fieldStart=%d" % (off, struct.unpack_from("<i", raw, off)[0]))
        for off in (72, 76):
            print("    +%d fieldCount=%d" % (off, struct.unpack_from("<H", raw, off)[0]))
