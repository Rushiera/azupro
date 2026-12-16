"""k194 — 任务实体工厂线索扫描（纯静态）

扫 dump.cs 里 `ETaskEntityDataProto` 的全部出现，找出「按 contentType 分发 TaskEntity」的
工厂方法/类（枚举之外的引用点）；顺带列出 `TaskEntityConditionBase` 的引用与
`TaskEntityBase.GetContentData<` 泛型实例表（看谁在用哪种数据）。

输出：stdout（限 300 条）+ 落盘 raw/dump-index/taskproto_hits.txt
"""
import io
import sys

DUMP = r"D:/Mau/WorkSpace/azupro/raw/azupro/raw/external/il2cppdumper/dump.cs"
OUT = r"D:/Mau/WorkSpace/azupro/raw/azupro/raw/dump-index/taskproto_hits.txt"
NEEDLES = ("ETaskEntityDataProto", "TaskEntityConditionBase")


def main() -> int:
    hits = []
    with io.open(DUMP, "r", encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f, 1):
            if any(n in line for n in NEEDLES):
                # 跳过枚举体自身（public const ETaskEntityDataProto）
                s = line.rstrip("\n")
                if len(s) > 180:
                    s = s[:180] + "…"
                hits.append(f"{i}\t{s}")
    print("### hits:", len(hits))
    for h in hits[:300]:
        print(h)
    with io.open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(hits) + "\n")
    print("### out:", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
