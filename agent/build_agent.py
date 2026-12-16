# -*- coding: utf-8 -*-
"""编译 agent（dwmapi_ui_mods.rs）→ 产物名带会话后缀。

为什么存在（todo #72-③）：两个会话同目录共写 `dwmapi_mods_v*.dll` 出现过 torn copy
（判例 `L3/history/azupro/2026-12-03_shared-build-output-torn-copy_判例.md`）——后写者
把先写者正在部署的字节截断。产物名带后缀后各会话各写各的，`agent/` 下永不互相覆盖。

用法:
  py-run workspace:azupro/raw/azupro/agent/build_agent.py --suffix s5 [--version 12] [--src dwmapi_ui_mods.rs]
缺省 suffix = 环境变量 AZUPRO_AGENT_SUFFIX，再退到 "local"。

判据: 回执 `OK|<dll>|<bytes>|<sha256前16>`；编译失败回 `ERR|RUSTC|<exit>` 并附 stderr 尾。
产物不自动成为「可上机版本」——那由 `run/known_good.json` 指针决定（round.py 只认它）。
"""
import hashlib
import os
import subprocess
import sys

AGENT = os.path.dirname(os.path.abspath(__file__))
RUSTC = r"D:\Mau\WorkSpace\tools\bench\rust\rustup\toolchains\1.99.0-x86_64-pc-windows-msvc\bin\rustc.exe"


def arg(argv, name, default=""):
    if name in argv:
        i = argv.index(name)
        if i + 1 < len(argv):
            return argv[i + 1]
    return default


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    src = arg(argv, "--src", "dwmapi_ui_mods.rs")
    ver = arg(argv, "--version", "12")
    suffix = arg(argv, "--suffix") or os.environ.get("AZUPRO_AGENT_SUFFIX") or "local"
    suffix = "".join(c for c in suffix if c.isalnum() or c in "-_")[:16] or "local"
    out = os.path.join(AGENT, "dwmapi_mods_v%s_%s.dll" % (ver, suffix))
    sp = os.path.join(AGENT, src)
    if not os.path.exists(sp):
        print("ERR|NO_SRC|%s" % sp)
        return 1
    if not os.path.exists(RUSTC):
        print("ERR|NO_RUSTC|%s" % RUSTC)
        return 1
    if os.path.exists(out):
        print("ERR|EXISTS|%s（换 --version 或 --suffix，不覆盖别人正在部署的件）" % out)
        return 1
    cmd = [RUSTC, "-O", "--edition", "2021", "--crate-type", "cdylib", src, "-o", out]
    # 导出序号契约（2026-12-11）：无 def 时 Rust 按名字导出、Base=1 —— 与系统 dwmapi
    # （Base=100 / 103 项 / 44 具名 + 59 无名）错位，按序号取 dwmapi 的模块会弹
    # 「无法定位序数 N」。def 由 `tools/gen_dwmapi_def.py` 从系统 DLL 的导出表生成。
    deff = arg(argv, "--def", os.path.join(AGENT, "dwmapi.def"))
    if os.path.exists(deff):
        cmd += ["-C", "link-arg=/DEF:%s" % deff]
    p = subprocess.run(cmd, cwd=AGENT, capture_output=True, timeout=180)
    if p.returncode != 0:
        err = (p.stderr or b"").decode("utf-8", "replace").strip().splitlines()
        print("ERR|RUSTC|exit=%d|%s" % (p.returncode, " / ".join(err[-6:])))
        return 1
    size = os.path.getsize(out)
    print("OK|%s|%d|%s" % (out, size, sha(out)[:16]))
    print("NOTE|未上机登记：要让它成为期望版本，显式改 run/known_good.json（sha256 + why + 一次真机 A/B）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
