"""k192 — 任务系统入口定位（纯静态）

目标（todo §⑲③ 顺位 4）：
  1) `Azur.Gameplay.Task` 命名空间里有哪些「管理器 / 服务 / 入口」类
  2) `TaskEntity*` 家族有多少种（任务节点种类枚举）
  3) `TaskEntityPackageDownloadComplete` 的类记录（行号 / 基类 / tdi）

输入：raw/dump-index/types.json（单行 JSON；{l,ns,k,n,b,tdi}）
输出：stdout 分组清单
"""
import json
import sys

IDX = r"D:/Mau/WorkSpace/azupro/raw/azupro/raw/dump-index/types.json"


def main() -> int:
    with open(IDX, "r", encoding="utf-8") as f:
        d = json.load(f)
    print("### types total:", len(d))

    tasks = [t for t in d if (t.get("ns") or "") == "Azur.Gameplay.Task"]
    print("### Azur.Gameplay.Task types:", len(tasks))

    kw = ("Manager", "Service", "Module", "System", "Root", "Runner",
          "Controller", "Center", "Component", "Factory", "Registry", "Hub")
    print("\n## 一、入口候选（名字含 Manager/Service/Module/…）")
    rows = []
    for t in tasks:
        n = t.get("n") or ""
        # 只看顶层类（不含 . 的嵌套）
        if "." in n:
            continue
        if any(k in n for k in kw):
            rows.append(t)
    for t in rows:
        print(f'{t["l"]}\t{t["k"]}\t{t["n"]}\tbase={t.get("b") or "-"}\ttdi={t.get("tdi")}')
    print("count:", len(rows))

    ents = [t for t in d if "TaskEntity" in (t.get("n") or "")]
    print("\n## 二、TaskEntity* 家族:", len(ents))
    for t in ents:
        n = t.get("n") or ""
        if "." in n:
            continue
        print(f'{t["l"]}\t{t["k"]}\t{t.get("ns")}\t{n}\tbase={t.get("b") or "-"}')

    print("\n## 三、目标类")
    for t in d:
        n = t.get("n") or ""
        if n in ("TaskEntityPackageDownloadComplete",
                 "TaskEntityPackageDownloadComplete.<>c",
                 "TaskEntityPackageDownloadComplete.<>c__DisplayClass"):
            print(json.dumps(t, ensure_ascii=False))

    # 四、命名空间近似（Task 系全部 ns 前缀）
    print("\n## 四、ns 含 Task 的全部命名空间（去重）")
    nss = sorted({(t.get("ns") or "") for t in d if "Task" in (t.get("ns") or "")})
    for ns in nss:
        cnt = sum(1 for t in d if (t.get("ns") or "") == ns)
        print(f'{ns}\t{cnt}')
    return 0


if __name__ == "__main__":
    sys.exit(main())
