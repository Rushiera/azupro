"""在二进制里按多编码（ASCII / UTF-16LE / GBK / UTF-8）搜关键词，给出偏移 + 上下文。

用法：python probe_text.py <file> <keyword1,keyword2,...>
判据：命中行 = 编码 / 偏移 / 前后文（可读片段）。
"""
import sys


def encodings():
    return [("ascii", "ascii"), ("utf16le", "utf-16le"), ("gbk", "gbk"), ("utf8", "utf-8")]


def safe(b):
    out = []
    for x in b:
        if 32 <= x < 127:
            out.append(chr(x))
        else:
            out.append(".")
    return "".join(out)


def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    path = sys.argv[1]
    kws = sys.argv[2].split(",")
    with open(path, "rb") as f:
        data = f.read()
    low = data.lower()
    for kw in kws:
        for name, enc in encodings():
            try:
                nb = kw.encode(enc)
            except Exception:
                continue
            nb_low = nb.lower()
            start = 0
            hits = 0
            while hits < 6:
                i = low.find(nb_low, start)
                if i < 0:
                    break
                start = i + 1
                hits += 1
                ctx = data[max(0, i - 40):i + 120]
                print(f"{name}\t0x{i:x}\t{kw}\t{safe(ctx)}")
            if hits:
                print(f"--- {kw} {name} hits={hits}")
    print("done")


if __name__ == "__main__":
    main()
