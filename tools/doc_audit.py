"""azupro CCBP 三面对账（只读）。

五项：
1) readme §三 子域索引声明的「N 册」vs 磁盘实际册数
2) todo.md 编号出现次数（撞号）+ K/R 代号覆盖
3) F-推理现场 目录数 / md 数 / _index 声明条数
4) project.md 文档索引里引用的路径是否存在
5) 三面里「超线」清单（readme >12KB、域 >250 行、档案 >120 行）
"""
import os
import re
import sys

CCBP = r"D:/Mau/CatCatBigParty"
L3 = CCBP + "/L3/azupro"
PJ = CCBP + "/Project/azupro"
WS = r"D:/Mau/WorkSpace"

ROOT_MAP = [
    ("ccbp:", CCBP + "/"),
    ("workspace:", WS + "/"),
    ("mau:", r"D:/Mau/WorkSpace/Mau/"),
    ("game:", r"D:/SteamLibrary/"),
    ("localgit:", r"D:/Mau/localGit/"),
]


def read(path):
    with open(path, "rb") as f:
        return f.read().decode("utf-8", "replace")


def resolve(token):
    for prefix, base in ROOT_MAP:
        if token.startswith(prefix):
            return base + token[len(prefix):].replace("\\", "/")
    return None


def main():
    out = sys.stdout
    readme = read(L3 + "/readme.md")
    todo = read(PJ + "/todo.md")
    project = read(PJ + "/project.md")

    out.write("[1] readme §三 子域索引 册数对账\n")
    # 抓形如 | xxx | `主件` | **6 册** / 单片（88 行） |
    for line in readme.split("\n"):
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4:
            continue
        third = cells[2]
        m = re.search(r"\*\*(\d+) 册", third)
        m1 = re.search(r"单片（(\d+) 行）", third)
        first = cells[1].strip("`")
        if m:
            declared = int(m.group(1))
            base = first.replace(".md", "")
            d = os.path.join(L3, base)
            actual = len([f for f in os.listdir(d) if f.endswith(".md")]) if os.path.isdir(d) else -1
            flag = "" if actual == declared else "  <<< MISMATCH"
            out.write("  %-28s declared=%s actual=%s%s\n" % (first, declared, actual, flag))
        elif m1:
            declared = int(m1.group(1))
            p = os.path.join(L3, first)
            actual = read(p).count("\n") + 1 if os.path.exists(p) else -1
            flag = "" if abs(actual - declared) <= 6 else "  <<< DRIFT"
            out.write("  %-28s declared=%s actual=%s L%s\n" % (first, declared, actual, flag))

    out.write("\n[2] todo.md 编号统计\n")
    ids = re.findall(r"`#(\d+)[a-z]?`", todo)
    from collections import Counter
    cnt = Counter(ids)
    dup = sorted([(k, v) for k, v in cnt.items() if v > 1], key=lambda x: -x[1])
    out.write("  编号出现总数=%d  唯一=%d  出现>1 的=%d\n" % (len(ids), len(cnt), len(dup)))
    for k, v in dup:
        out.write("  #%-6s x%d\n" % (k, v))
    out.write("  K/R 代号行数=%d\n" % len(re.findall(r"K/R\d-\d", todo)))

    # 定义行（表格首列即编号）：同号多行 = 真撞号
    defs = Counter()
    defline = {}
    for no, line in enumerate(todo.split("\n"), 1):
        m = re.match(r"^\|\s*`?#(\d+)([a-z]?)`?\s*\|", line)
        if m:
            key = m.group(1) + m.group(2)
            defs[key] += 1
            defline.setdefault(key, []).append(no)
    dupdef = sorted([(k, v) for k, v in defs.items() if v > 1], key=lambda x: -x[1])
    out.write("  定义行编号=%d 个（唯一 %d）· 真撞号（同号多定义行）=%d\n" % (
        sum(defs.values()), len(defs), len(dupdef)))
    for k, v in dupdef:
        out.write("  #%-7s x%d  行 %s\n" % (k, v, defline[k]))

    out.write("\n[3] F-推理现场\n")
    fdir = L3 + "/F-推理现场"
    dirs = [d for d in os.listdir(fdir) if os.path.isdir(os.path.join(fdir, d))]
    mds = [f for f in os.listdir(fdir) if f.endswith(".md")]
    idx = read(fdir + "/_index.md")
    out.write("  判定目录=%d  md 文件=%d（含 %d 个 _index-YYYY-MM-DD）\n" % (len(dirs), len(mds), len(mds) - 1))
    out.write("  主 _index.md 行数=%d\n" % (idx.count("\n") + 1))
    for line in idx.split("\n")[:12]:
        if line.strip():
            out.write("    | %s\n" % line[:160])

    out.write("\n[4] project.md 文档索引 路径存在性\n")
    missing = []
    seen = set()
    for token in re.findall(r"`(ccbp:[^`]+|workspace:[^`]+)`", project):
        token = token.strip()
        if token in seen:
            continue
        seen.add(token)
        p = resolve(token)
        if p is None:
            continue
        if not os.path.exists(p):
            missing.append(token)
    out.write("  引用路径 %d 个，缺失 %d 个\n" % (len(seen), len(missing)))
    for m in missing:
        out.write("    MISSING %s\n" % m)

    out.write("\n[5] L3 主件 / 分册 超线（>250 行）\n")
    for dirpath, dirnames, filenames in os.walk(L3):
        dirnames[:] = [d for d in dirnames if d != "F-推理现场"]
        for name in filenames:
            if not name.endswith(".md"):
                continue
            p = os.path.join(dirpath, name)
            lines = read(p).count("\n") + 1
            size = os.path.getsize(p)
            if lines > 250 or size > 20000:
                out.write("  %5d L %7d B  %s\n" % (lines, size, os.path.relpath(p, L3).replace("\\", "/")))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()
