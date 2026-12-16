# -*- coding: utf-8 -*-
"""k183_meta_literals.py —— 解密后 global-metadata.dat 的**字符串字面量表**检索。

为什么不用 printable-run 扫：metadata 的 stringLiteralData 是拼接块，按 run 扫会把相邻字面量粘成一条
（实测出现 `...jumpLateralSpeedjumpMode...` 这种），判据不可用。正确入口是 Il2CppStringLiteral 表
（stringLiteralOffset，每项 8 B：length + dataIndex），逐条还原真实字面量。

用法：
  py-run workspace:azupro/raw/azupro/run/k183_meta_literals.py --lit Move            # 含子串
  py-run workspace:azupro/raw/azupro/run/k183_meta_literals.py --lit Move,Walk --exact-only
  py-run workspace:azupro/raw/azupro/run/k183_meta_literals.py --re "^[A-Za-z]+/[A-Za-z]+$"   # 正则
  py-run workspace:azupro/raw/azupro/run/k183_meta_literals.py --count               # 只报总数

判据：每条输出「字面量原文」，可直接回 dump.cs / 资源包对；0 命中打 NOT_FOUND（不是错误）。
边界：只读；不写盘。
"""
import os
import re
import struct
import sys

RUN = os.path.dirname(os.path.abspath(__file__))
META = os.path.normpath(os.path.join(RUN, "..", "raw", "external", "global-metadata.decrypted.dat"))

HDR_NAMES = [
    "sanity", "version", "stringLiteralOffset", "stringLiteralSize", "stringLiteralDataOffset", "stringLiteralDataSize",
    "stringOffset", "stringSize", "eventsOffset", "eventsSize", "propertiesOffset", "propertiesSize",
    "methodsOffset", "methodsSize", "parameterDefaultValuesOffset", "parameterDefaultValuesSize",
    "fieldDefaultValuesOffset", "fieldDefaultValuesSize", "fieldAndParameterDefaultValueDataOffset", "fieldAndParameterDefaultValueDataSize",
    "fieldMarshaledSizesOffset", "fieldMarshaledSizesSize", "parametersOffset", "parametersSize",
    "fieldsOffset", "fieldsSize", "genericParametersOffset", "genericParametersSize",
    "genericParameterConstraintsOffset", "genericParameterConstraintsSize", "genericContainersOffset", "genericContainersSize",
    "nestedTypesOffset", "nestedTypesSize", "interfacesOffset", "interfacesSize",
    "vtableMethodsOffset", "vtableMethodsSize", "interfaceOffsetsOffset", "interfaceOffsetsSize",
    "typeDefinitionsOffset", "typeDefinitionsSize", "imagesOffset", "imagesSize", "assembliesOffset", "assembliesSize",
    "fieldRefsOffset", "fieldRefsSize",
]


def literals(data, hdr):
    slo, sls = hdr["stringLiteralOffset"], hdr["stringLiteralSize"]
    sldo = hdr["stringLiteralDataOffset"]
    n = sls // 8
    out = []
    for i in range(n):
        length, data_index = struct.unpack_from("<Ii", data, slo + i * 8)
        if length <= 0 or length > 4096:
            continue
        raw = data[sldo + data_index: sldo + data_index + length]
        try:
            s = raw.decode("utf-8")
        except Exception:
            continue
        out.append(s)
    return out


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if not os.path.exists(META):
        print("META_NOT_FOUND %s" % META)
        return 1
    data = open(META, "rb").read()
    hdr = {n: struct.unpack_from("<i", data, i * 4)[0] for i, n in enumerate(HDR_NAMES)}
    lits = literals(data, hdr)
    print("meta=%s literals=%d (table=%d B)" % (os.path.basename(META), len(lits), hdr["stringLiteralSize"]))

    if "--count" in argv:
        return 0

    if "--re" in argv:
        pat = re.compile(argv[argv.index("--re") + 1])
        hits = sorted({s for s in lits if pat.fullmatch(s)})
        print("re=%r unique=%d" % (pat.pattern, len(hits)))
        for s in hits[:300]:
            print("  %s" % s)
        if not hits:
            print("NOT_FOUND（0 命中，不是错误）")
        return 0

    if "--lit" in argv:
        kws = [k.strip() for k in argv[argv.index("--lit") + 1].split(",") if k.strip()]
        exact = "--exact-only" in argv
        if exact:
            hits = sorted({s for s in lits if s in kws})
        else:
            hits = sorted({s for s in lits if any(k.lower() in s.lower() for k in kws)})
        print("lit=%s exact=%s unique=%d" % (kws, exact, len(hits)))
        for s in hits[:300]:
            print("  %s" % s)
        if not hits:
            print("NOT_FOUND（0 命中，不是错误）")
        return 0

    if "--prefixes" in argv:
        minn = int(argv[argv.index("--prefixes") + 1]) if len(argv) > argv.index("--prefixes") + 1 and not argv[argv.index("--prefixes") + 1].startswith("--") else 1
        groups = {}
        for s in lits:
            if "/" not in s or len(s) > 64:
                continue
            pre = s.split("/", 1)[0]
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", pre):
                continue
            groups.setdefault(pre, set()).add(s)
        print("prefixes=%d (min examples=%d)" % (len(groups), minn))
        for pre in sorted(groups, key=lambda k: -len(groups[k])):
            ex = sorted(groups[pre])[:3]
            print("  %-28s %4d  %s" % (pre, len(groups[pre]), " | ".join(ex)))
        return 0

    print("usage: k183_meta_literals.py --lit a,b [--exact-only] | --re <regex> | --count")

    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
