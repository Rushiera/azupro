# -*- coding: utf-8 -*-
"""离线自检：`--wm-body-file` 的读取 / 校验链（todo #114；不起游戏、不占 32001）。

为什么需要：2026-12-04 的 701 轮整轮作废，根因是 gate 只认共享死名 `worldmap_notify.hex`，
被并行会话覆盖后「推出去的体不是本轮生成的那份」。修法是 `--wm-body-file` + 日志记
`body_sha256` / `src.file_sha256`；这份自检把「读文件 → 解 hex → 算校验值」这段离线跑一遍，
改坏了立刻能看见（判例 2026-12-04_bytes-join-bytes-selftest-gap 的同族教训：自检没覆盖的行会坏）。

四条判据（任一不过即 FAIL）：
  1. body 字节 == wm_notify.build(...) 生成的那份（同参数同字节）；
  2. src.file_sha256 == sha256(文件原始字节)（与 `file-hash` 工具同口径）；
  3. src 里带 path / size / mtime，且 path == 传入的 --wm-body-file；
  4. 文件不存在时 body 为空、src.ok=False（不许静默回落成共享死名）。

跑法：py-run workspace:azupro/raw/azupro/run/k161_wm_body_selftest.py
"""
import hashlib
import importlib
import os
import sys

RUN_DIR = os.path.dirname(os.path.abspath(__file__))
if RUN_DIR not in sys.path:
    sys.path.insert(0, RUN_DIR)

TMP = os.path.join(RUN_DIR, "_selftest_wm_body.hex")
MISSING = os.path.join(RUN_DIR, "_selftest_wm_body_missing.hex")

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name, (" · " + detail) if detail else ""))


def load(flag_path):
    """按给定 --wm-body-file 重新导入 gate_server，返回 load_worldmap_body()。"""
    sys.argv = ["gate_server.py", "--worldmap", "--wm-body-file", flag_path]
    for m in ("gate_server", "gate_crypto"):
        if m in sys.modules:
            del sys.modules[m]
    gs = importlib.import_module("gate_server")
    return gs.load_worldmap_body()


def main():
    import wm_notify

    body = wm_notify.build(701, 701001, cmd=256, creator_id=10001, player_id=10001,
                           notify_id=10001, players=[10001])
    with open(TMP, "w", encoding="utf-8") as f:
        f.write(body.hex())
    raw = open(TMP, "rb").read()

    got, src = load(TMP)
    check("1 body 与生成字节一致", got == body, "%d B" % len(got))
    check("2 src.file_sha256 == sha256(文件原始字节)", src.get("file_sha256") == hashlib.sha256(raw).hexdigest(),
          (src.get("file_sha256") or "")[:16])
    check("3 src 带 path/size/mtime 且 path 指传入文件",
          src.get("ok") and src.get("path") == TMP and src.get("size") == len(raw) and bool(src.get("mtime")),
          "size=%s mtime=%s" % (src.get("size"), src.get("mtime")))
    check("4 body_sha256 可复算（对二进制体）",
          hashlib.sha256(got).hexdigest() == hashlib.sha256(body).hexdigest(),
          hashlib.sha256(got).hexdigest()[:16])

    if os.path.exists(MISSING):
        os.remove(MISSING)
    empty, msrc = load(MISSING)
    check("5 文件缺失 → body 空 + src.ok=False（不回落共享名）",
          empty == b"" and msrc.get("ok") is False and "err" in msrc,
          str(msrc.get("err"))[:60])

    try:
        os.remove(TMP)
    except OSError:
        pass

    bad = [n for n, ok, _ in results if not ok]
    print("结论: %s（%d/%d）" % ("ALL_PASS" if not bad else "FAIL " + ", ".join(bad),
                               len(results) - len(bad), len(results)))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
