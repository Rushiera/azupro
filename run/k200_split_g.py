# -*- coding: utf-8 -*-
"""G-观测面 拆域（481 行 → 主件 + 7 册）。

为什么用脚本而不是手抄：原文件 481 行里有 5 处 U+FEFF 零宽字符与若干空节标记，
手抄必丢；按 H2 / H3 切片是零改写，可核对（Σ 册行数 + 主件 §一 行数 ≈ 原文行数）。

用法：
  py-run workspace:azupro/raw/azupro/run/k200_split_g.py --dry     # 只打印计划，不写盘
  py-run workspace:azupro/raw/azupro/run/k200_split_g.py --apply   # 写 7 册 + 覆写主件
"""
import io
import os
import sys

SRC = r"D:\Mau\CatCatBigParty\L3\azupro\G-观测面.md"
OUTDIR = r"D:\Mau\CatCatBigParty\L3\azupro\G-观测面"

HEADS = {
    "二": ("01-计数器口径与自检.md", "G/01 — 计数器口径与自检",
           "> 基线：2026-12-05（拆自 `G-观测面.md`）· **册内保留全局节号 §二 / §四**\n"
           "> 这册回答：哪个计数器能判「到达」、每个 0 读数要配什么对照、哪些判据已经作废。"),
    "三": ("02-阶段矩阵与实验纪律.md", "G/02 — 阶段矩阵与实验纪律",
           "> 基线：2026-12-05（拆自 `G-观测面.md`）· **册内保留全局节号 §三 / §六 / §八**\n"
           "> 这册回答：一轮实验在哪个阶段能调什么命令、起轮前后的九条纪律、复跑命令一页。"),
    "五": ("03-agent台账与退役项.md", "G/03 — agent 台账与退役观测项",
           "> 基线：2026-12-05（拆自 `G-观测面.md`）· **册内保留全局节号 §五 / §九**\n"
           "> 这册回答：现役 agent 是哪一版（按 SHA256 认）、哪些观测手段已经退役、看到旧痕迹怎么处置。"),
    "七": ("04-假信号汇总.md", "G/04 — 假信号汇总",
           "> 基线：2026-12-05（拆自 `G-观测面.md`）· **册内保留全局节号 §七**\n"
           "> 这册回答：哪些读数有值但不算事实、真相是什么、怎么取真值。"),
    "十": ("05-输入注入与主控读数.md", "G/05 — 输入注入通道与主控读数",
           "> 基线：2026-12-05（拆自 `G-观测面.md`）· **册内保留全局节号 §十（10.1–10.3）**\n"
           "> 这册回答：四类注入通道各能证明什么、主控实体怎么读、注入前的三条准入律。"),
    "十一a": ("06-输入链路与焦点守卫.md", "G/06 — 输入链路与焦点守卫",
              "> 基线：2026-12-05（拆自 `G-观测面.md`）· **册内保留全局节号 §十一（11.1–11.4）**\n"
              "> 这册回答：注入后角色不动时按哪条链查、`PlayerMoveFocusGuard` 拦什么、六条只读读数、四条不要重试。"),
    "十一b": ("07-forbid状态机与鼠标锁.md", "G/07 — forbid 状态机与鼠标锁",
              "> 基线：2026-12-05（拆自 `G-观测面.md`）· **册内保留全局节号 §十一（11.5–11.9）**\n"
              "> 这册回答：三路口径分裂的实测、`ForbidInput` 的 map 状态机、reason 怎么读与并案、鼠标锁写入面、任务面 forbid（`TaskRecovery=27`）。"),
}

BOOKS = [
    ("01-计数器口径与自检.md", ["二", "四"]),
    ("02-阶段矩阵与实验纪律.md", ["三", "六", "八"]),
    ("03-agent台账与退役项.md", ["五", "九"]),
    ("04-假信号汇总.md", ["七"]),
    ("05-输入注入与主控读数.md", ["十"]),
    ("06-输入链路与焦点守卫.md", ["十一a"]),
    ("07-forbid状态机与鼠标锁.md", ["十一b"]),
]

HEADER = """# G — 观测面与实验轮纪律（索引）

> 基线：2026-12-05（拆域：481 行 → 主件 + 7 册）· 入口 `workspace:azupro/raw/azupro/run/round.py`（现场检查）· 探针 `run/probe.py` · agent `agent/dwmapi_ui_mods.rs`
> 这域回答：一轮实验能看什么、每个计数器精确是什么口径、哪些读数已经作废、什么时机能调什么命令、怎么防止一次起游戏只验一个假设。
> 边界：协议语义结论 → `B-接入面.md`；静态反编译 → `D-静态反编译面.md`；判定现场 → `F-推理现场/`。本域只管「怎么看、怎么算、什么时候别看」。
> 🔴 **本件是索引，正文按节分 7 册**。**册内保留全局节号**（§二…§十一）——全库引用写 `G-观测面.md` §N，改号会让它们断裂。

---

## 〇、上工自检（3 分钟）

| 件 | 判据 | 复位 |
|:--|:--|:--|
| 现场一屏 | `py-run workspace:azupro/raw/azupro/run/round.py status`：无锁 / 无游戏 / 32001 空闲 / 部署件 = `known_good` | 残留 → `round.py release` + helper `close` |
| 判线 | `py-run workspace:azupro/raw/azupro/run/k187_fg.py`：`foreground.text` 是不是她的窗口 | **她在用 → 只做静态**（§六-1） |
| 口径 | 新 hook / 换 agent → `selftest` 先跑离线（§二） | `pass:false` → 先修口径，不做实验 |
| 轮次锁 | `round.py preflight` → `claim --purpose "<本轮假设>"` | 他人轮在跑 → 只读，不抢 |

"""

INDEX = """
---

## 二、我要 → 去

| 我要 | 去 |
|:--|:--|
| 判「这个 0 读数能不能用」 | §二 口径表 + 自证三问 → `01-计数器口径与自检.md` |
| 改口径 / 换 agent 后验自检 | §二 selftest → `01` · §五 台账 → `03` |
| 这一轮在什么阶段能调什么命令 | §三 阶段矩阵 → `02-阶段矩阵与实验纪律.md` |
| 起轮前后的纪律（锁 / 前台 / 候选版本） | §六 → `02` |
| 复跑命令一页 | §八 → `02` |
| 哪些判据已经作废 | §四 → `01` · §九 → `03` |
| 某个读数是不是假的 | §七 → `04-假信号汇总.md` |
| 注入通道怎么选 / 主控实体怎么读 / 准入三律 | §十（10.1–10.3）→ `05-输入注入与主控读数.md` |
| 注入后角色不动 / 输入链有几道闸 | §11.1–§11.4 → `06-输入链路与焦点守卫.md` |
| forbid reason 怎么读 / map 三口径 / reason 并案 | §11.5–§11.7 → `07-forbid状态机与鼠标锁.md` |
| `playerMouseLock` 从哪来 | §11.8 → `07` |
| 任务面 forbid（`TaskRecovery=27`）与 9853 下行 | §11.9 → `07` · `D-静态反编译面/14` §四十四 |

## 三、分册

| 册 | 全局节号 | 装什么 | 何时读 |
|:--|:--|:--|:--|
| `01-计数器口径与自检.md` | §二 · §四 | 计数器口径表（✅/❌）· 自证三问 · `selftest` 七项 · 已废判据 13 条 | 任何「没到 / 没消费」的结论之前 |
| `02-阶段矩阵与实验纪律.md` | §三 · §六 · §八 | 五阶段矩阵（进入判据 / 允许 / 禁止）· 一轮多假设 · 九条纪律 · 复跑命令 | 起一轮实验之前与之中 |
| `03-agent台账与退役项.md` | §五 · §九 | agent 各版字节 / SHA 与能力 · 退役观测项 3 条与处置 | 换件、查「这版能不能用」 |
| `04-假信号汇总.md` | §七 | 12 条跨域假信号（gate 端口分食 / MJLog mtime / proc-start·stop 回执 …） | 报状态「不对」之前 |
| `05-输入注入与主控读数.md` | §十（10.1–10.3） | 四通道判据表 · 主控八读数 · 准入三律 | 任何注入实验 |
| `06-输入链路与焦点守卫.md` | §11.1–§11.4 | 链与五道闸 · `PlayerMoveFocusGuard`（点积 ≥0.95）· 六条只读读数 · 四条不要重试 | 判「注入后不动」第一步 |
| `07-forbid状态机与鼠标锁.md` | §11.5–§11.9 | 三口径分裂实测 · `ForbidInput` 状态机 · reason 读法 / 前缀判据 / 并案表 · 鼠标锁写入面 · 任务面 forbid | 判 forbid、判鼠标锁 |

## 四、维护

| 触发 | 动作 |
|:--|:--|
| 某条读数被证伪 | 进 `01`（口径表状态列）或 `03`（退役项），不新开节 |
| 新增一类「什么时候别看」 | `04` 追加一行 |
| 新增输入面发现 | `05`（通道 / 主控）· `06`（链路）· `07`（forbid / 锁） |
| 册 > 250 行 | 按主题再切一册，同步 §三 表 |
| 拆域 / 合并 | 主件只留索引；**节号永不在册内改** |
"""


def load():
    raw = io.open(SRC, encoding="utf-8").read()
    if raw.startswith("\ufeff"):
        raw = raw[1:]
    return raw.split("\n")


def find_h2(lines, pref):
    for i, ln in enumerate(lines):
        if ln.startswith(pref):
            return i
    return -1


def main(argv):
    apply = "--apply" in argv
    lines = load()
    keys = ["一", "二", "三", "四", "五", "六", "七", "八", "九", "十", "十一"]
    idx = {}
    for k in keys:
        idx[k] = find_h2(lines, "## %s、" % k)
        if idx[k] < 0:
            print("ERR|MISSING_H2|%s" % k)
            return 2
    spans = {}
    for i, k in enumerate(keys):
        s = idx[k]
        e = idx[keys[i + 1]] if i + 1 < len(keys) else len(lines)
        spans[k] = (s, e)

    # §十一 按 H3 11.5 再切一刀（11.1–11.4 = 链路 / 11.5–11.9 = forbid 状态机）
    s11, e11 = spans["十一"]
    cut = -1
    for i in range(s11, e11):
        if lines[i].startswith("### 11.5") or ("\ufeff### 11.5" in lines[i]):
            cut = i
            break
    if cut < 0:
        print("ERR|MISSING_H3|11.5")
        return 2
    spans["十一a"] = (s11, cut)
    spans["十一b"] = (cut, e11)

    chunks = {}
    total = 0
    for book, ks in BOOKS:
        body = []
        for k in ks:
            s, e = spans[k]
            seg = lines[s:e]
            while seg and seg[-1].strip() == "":
                seg = seg[:-1]
            # 去掉段首可能残留的零宽空段标记（保留节标题）
            if k == "十一b" and seg and seg[0].lstrip("\ufeff").strip() == "":
                seg = seg[1:]
                while seg and seg[0].lstrip("\ufeff").strip() == "":
                    seg = seg[1:]
            body.append("\n".join(seg))
        t = "\n\n".join(body)
        chunks[book] = t
        total += len(t.split("\n"))
        print("BOOK|%s|lines=%d|secs=%s" % (book, len(t.split("\n")), "+".join(ks)))

    sec1 = lines[idx["一"]:idx["二"]]
    while sec1 and sec1[-1].strip() == "":
        sec1 = sec1[:-1]
    main_text = HEADER + "\n".join(sec1) + "\n" + INDEX
    print("MAIN|lines=%d" % len(main_text.split("\n")))
    print("SUM|covers=%d|src=%d" % (total + len(sec1), len(lines)))

    if not apply:
        print("DRY|no write")
        return 0

    if not os.path.isdir(OUTDIR):
        os.makedirs(OUTDIR)
    for book, ks in BOOKS:
        name, title, note = HEADS[ks[0]]
        text = "# %s\n\n%s\n\n%s\n" % (title, note, chunks[book])
        p = os.path.join(OUTDIR, name)
        io.open(p, "w", encoding="utf-8", newline="\n").write(text)
        print("WROTE|%s|%d B" % (name, len(text.encode("utf-8"))))
    io.open(SRC, "w", encoding="utf-8", newline="\n").write(main_text + "\n")
    print("WROTE|G-观测面.md|%d B" % len(main_text.encode("utf-8")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
