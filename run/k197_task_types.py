"""k197 — 任务协议数据类定位（types.json 按名字子串扫）

用法：py-run run/k197_task_types.py <substr> [<substr2> ...]
输出：类型清单（l / k / ns / n / b）+ 每个类型在 dump.cs 的起点行
"""
import json
import sys

IDX = r"D:/Mau/WorkSpace/azupro/raw/azupro/raw/dump-index/types.json"


def main(argv):
    if len(argv) < 2:
        print("usage: k197_task_types.py <substr> [<substr2> ...]")
        return 2
    with open(IDX, "r", encoding="utf-8") as f:
        d = json.load(f)
    for sub in argv[1:]:
        print(f"## {sub}")
        n = 0
        for t in d:
            nm = t.get("n") or ""
            if sub.lower() in nm.lower() and "." not in nm:
                print(f'{t["l"]}\t{t["k"]}\t{t.get("ns")}\t{nm}\tbase={t.get("b") or "-"}')
                n += 1
                if n >= 40:
                    print("  …(cap 40)")
                    break
        print(f"  count(top-level)={n}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
