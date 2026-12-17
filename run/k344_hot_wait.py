# -*- coding: utf-8 -*-
"""k344_hot_wait.py — 等游戏进世界（最新 MJLog 出现 SceneReady）→ 应用热层：live_up → k274（失败重试）。

为什么需要（2026-12-17 二轮 e2e ② 发现）：start bat 旧 [10/10] 固定 `timeout 35` 后就跑
live_up + k274 —— 命中在登录页时 `waterMarkManager` 模块还没加载（`package.loaded` 里没有）
→ k274 `ERR::[string "chunk"]:1: attempt to index a nil value (local 'm')` → guard 永不装上
（60 s 刷新会把水印带回来 = 热层丢了）。

本脚本：轮询**当前这局** MJLog（mtime 新鲜）里的 `SceneReady`（同 k168 的判据）→ 到了再跑
live_up（tick / hide / i18n；国服 live_up 自己跳 i18n）→ k274 重试到 `guard=on`。

用法：
  py-run workspace:azupro/raw/azupro/run/k344_hot_wait.py [--timeout 240] [--interval 3]
      [--logdir <目录>] [--no-wait]
  Log 目录：--logdir → 环境变量 AZUPRO_LOG_DIR → 主仓 azupro-setup.json 的 game 根 +
  PersistentDataPath/Log → 默认日服路径。
判据：
  `SCENE|ready=1|file=<name>|elapsed=<s>` → `HOT|live_up=ok` → `GUARD|on|attempts=<n>`（退出码 0）
  超时：`SCENE|ready=0|...`（仍然 best-effort 应用），退出码 1
"""
import glob
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_LOG = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\PersistentDataPath\Log"

if hasattr(sys.stdout, "reconfigure") and not sys.stdout.isatty():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass


def _arg(argv, name, default=None):
    if name in argv:
        i = argv.index(name)
        if i + 1 < len(argv):
            return argv[i + 1]
    return default


def _logdir(argv):
    v = _arg(argv, "--logdir")
    if v and os.path.isdir(v):
        return v
    env = os.environ.get("AZUPRO_LOG_DIR")
    if env and os.path.isdir(env):
        return env
    sj = os.path.join(HERE, "..", "..", "..", "azupro-setup.json")
    try:
        with open(sj, encoding="utf-8") as f:
            g = json.load(f).get("game")
        if g:
            p = os.path.join(g, "PersistentDataPath", "Log")
            if os.path.isdir(p):
                return p
    except Exception:  # noqa: BLE001
        pass
    return DEFAULT_LOG


def _newest(logdir):
    try:
        files = glob.glob(os.path.join(logdir, "MJLog_*.log"))
    except OSError:
        files = []
    if not files:
        return None
    return max(files, key=os.path.getmtime)


def _tail_has(path, needle, max_bytes=262144):
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            f.seek(max(0, size - max_bytes))
            blob = f.read()
        return needle in blob.decode("utf-8", "replace")
    except OSError:
        return False


def _run(py, script, timeout=120):
    try:
        r = subprocess.run([py, os.path.join(HERE, script)], capture_output=True, timeout=timeout)
        return r.returncode, (r.stdout or b"").decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        return -1, "ERR|%s" % exc


def main():
    argv = sys.argv[1:]
    timeout = float(_arg(argv, "--timeout", "240"))
    interval = float(_arg(argv, "--interval", "3"))
    no_wait = "--no-wait" in argv
    logdir = _logdir(argv)

    t0 = time.time()
    ready = False
    name = ""
    while True:
        p = _newest(logdir)
        if p:
            name = os.path.basename(p)
            # 只认「当前这局」的日志：mtime 必须是刚写过的（旧日志的 SceneReady 不算）
            try:
                fresh = (t0 - os.path.getmtime(p)) <= 180
            except OSError:
                fresh = False
            if fresh and _tail_has(p, "SceneReady"):
                ready = True
                break
        if no_wait or time.time() - t0 >= timeout:
            break
        time.sleep(interval)
    print("SCENE|ready=%d|file=%s|elapsed=%.1fs" % (1 if ready else 0, name, time.time() - t0))

    py = sys.executable
    # ① live_up（tick / hide / i18n —— 国服 live_up 自己跳 i18n）：失败重试 ≤3 次
    lrc, lout = -1, ""
    for _ in range(3):
        lrc, lout = _run(py, "live_up.py", 120)
        if lrc == 0:
            break
        time.sleep(3.0)
    print("HOT|live_up=%s" % ("ok" if lrc == 0 else "rc=%d" % lrc))
    for line in (lout or "").splitlines():
        print("  live_up| " + line)

    # ② k274：模块没加载时重试到 guard=on（≤10 次 / 间隔 3 s）
    guard = False
    gout = ""
    attempts = 0
    for attempts in range(1, 11):
        _grc, gout = _run(py, "k274_wm_guard.py", 60)
        if "guard=on" in (gout or ""):
            guard = True
            break
        time.sleep(3.0)
    print("GUARD|%s|attempts=%d" % ("on" if guard else "fail", attempts))
    for line in (gout or "").splitlines():
        print("  k274| " + line)
    return 0 if (ready and lrc == 0 and guard) else 1


if __name__ == "__main__":
    sys.exit(main())
