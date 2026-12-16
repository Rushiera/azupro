"""k193 — dump.cs 里 PackageDownloadComplete 全部出现（按行 + 截断内容）

用途：确认 `TaskEntityPackageDownloadComplete`（action 类）与
`TaskCondPackageDownloadCompleteData`（条件 proto 16600）在 IL2CPP 侧的全貌：
  - 出现处清单（行号 / 内容前 160 字符）
  - 附近出现的 `TaskEntityCond*` / `ConditionBase*` 类名（判断条件节点由谁实现）

输出：stdout（限 200 条）+ 落盘 raw/dump-index/pkgdl_hits.txt
"""
import io
import sys

DUMP = r"D:/Mau/WorkSpace/azupro/raw/azupro/raw/external/il2cppdumper/dump.cs"
OUT = r"D:/Mau/WorkSpace/azupro/raw/azupro/raw/dump-index/pkgdl_hits.txt"
NEEDLES = ("PackageDownloadComplete",)


def main() -> int:
    hits = []
    with io.open(DUMP, "r", encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f, 1):
            if any(n in line for n in NEEDLES):
                s = line.rstrip("\n")
                if len(s) > 200:
                    s = s[:200] + "…"
                hits.append(f"{i}\t{s}")
    print("### hits:", len(hits))
    for h in hits[:200]:
        print(h)
    with io.open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(hits) + "\n")
    print("### out:", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
