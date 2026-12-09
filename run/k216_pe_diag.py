# -*- coding: utf-8 -*-
"""PE 节表与 x64 call 形态诊断（k215 自检失败时用）。

用法：python k216_pe_diag.py <dll>
输出：逐节 name/vaddr/vsize/rawsize/rawptr + E8 计数 + E9 计数 + FF15 计数。
"""
import sys

import pefile

dll = sys.argv[1]
pe = pefile.PE(dll, fast_load=True)
print("imagebase=%x entry=%x" % (pe.OPTIONAL_HEADER.ImageBase, pe.OPTIONAL_HEADER.AddressOfEntryPoint))
print("nsections=%d" % pe.FILE_HEADER.NumberOfSections)
for sec in pe.sections:
    name = sec.Name.rstrip(b"\x00").decode("latin1")
    print(
        "%-10s vaddr=%08x vsize=%08x rawsize=%08x rawptr=%08x ch=%08x"
        % (name, sec.VirtualAddress, sec.Misc_VirtualSize, sec.SizeOfRawData, sec.PointerToRawData,
           sec.Characteristics)
    )
    if sec.SizeOfRawData and sec.SizeOfRawData < 256 * 1024 * 1024:
        with open(dll, "rb") as fh:
            fh.seek(sec.PointerToRawData)
            blob = fh.read(sec.SizeOfRawData)
        print(
            "  e8=%d e9=%d ff15=%d"
            % (blob.count(b"\xe8"), blob.count(b"\xe9"), blob.count(b"\xff\x15"))
        )
