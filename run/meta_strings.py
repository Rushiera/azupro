# -*- coding: utf-8 -*-
"""只读：抽取 metadata 中指定字节偏移附近的 ASCII 字符串。"""
import re
import sys

PATH = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\il2cpp_data\Metadata\global-metadata.dat"


def strings_in(data, start, end):
    chunk = data[start:end]
    out = []
    for m in re.finditer(rb"[\x20-\x7e]{3,}", chunk):
        s = m.group().decode("ascii", "replace")
        out.append(s)
    return out


def main():
    data = open(PATH, "rb").read()
    terms = sys.argv[1:] or ["R_CODE", "ErrorCode", "Secret", "yostar"]
    for term in terms:
        for enc in ("ascii", "utf-16le"):
            nb = term.encode(enc)
            start = 0
            while True:
                i = data.find(nb, start)
                if i < 0:
                    break
                start = i + 1
                print("== %s @%d (%s)" % (term, i, enc))
                ss = strings_in(data, max(0, i - 2000), i + 3000)
                # 去重保序
                seen = set()
                for s in ss:
                    if s in seen:
                        continue
                    seen.add(s)
                    if len(s) >= 3:
                        print("   ", s)
                print()


if __name__ == "__main__":
    main()
