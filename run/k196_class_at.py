"""k196 — 按 dump.cs 行号找所属类（types.json 的 l 字段）

用法：py-run run/k196_class_at.py <line> [line2 ...]
输出：每个行号 → 最近的前置类型记录（l / k / ns / n / b / tdi）
"""
import json
import sys

IDX = r"D:/Mau/WorkSpace/azupro/raw/azupro/raw/dump-index/types.json"


def main(argv):
    if len(argv) < 2:
        print("usage: k196_class_at.py <line> [line2 ...]")
        return 2
    with open(IDX, "r", encoding="utf-8") as f:
        d = json.load(f)
    # 按 l 排序（types.json 本就有序）
    rows = sorted((int(t["l"]), t) for t in d if t.get("l") is not None)
    for a in argv[1:]:
        target = int(a, 0)
        best = None
        for l, t in rows:
            if l <= target:
                best = t
            else:
                break
        if best is None:
            print(f"{target} -> (none)")
            continue
        print(f'{target} -> l={best["l"]} k={best["k"]} ns={best.get("ns")} n={best.get("n")} '
              f'base={best.get("b")} tdi={best.get("tdi")}')
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
