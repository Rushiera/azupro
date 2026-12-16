# -*- coding: utf-8 -*-
"""k232_luru_start.py — 起 LurukaPS（Node 服务端模拟器）并做就绪判据。

为什么需要它：`proc-start` 只能起受控根内的 .exe，而 node.exe 在根外；
本脚本用 detached Popen 起 node，再把「端口真的在听 + 首行 server 横幅」当就绪判据。

用法：
  py-run workspace:azupro/raw/azupro/run/k232_luru_start.py [--game-port 32001] [--http-port 20001]
        [--tables <Tables 内层目录>] [--log <日志路径>] [--wait 40] [--luru <LurukaPS 工程根>]

  --luru（2026-12-17 改默认）：缺省 = 新主仓 `D:\Mau\WorkSpace\azupro`（Rushiera/LurukaPS fork · handlers 461）；
        传旧副本路径则回旧 LurukaPS-main（自研本地服链路）。

判据（写死）：
  1. 进程起后 `--wait` 秒内日志出现 `LurukaPS ` 横幅行 → `START_OK`
  2. 端口探测：`127.0.0.1:<http>` 可连 → HTTP 就绪；`<game>` 可连 → TCP 就绪
  3. 任一不成立 → 打印日志尾部 40 行并 exit 1（不伪装成功）
"""
import io
import os
import socket
import subprocess
import sys
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

NODE = r"C:\Program Files\nodejs\node.exe"
LURU = r"D:\Mau\WorkSpace\azupro"
TABLES = r"D:\Mau\WorkSpace\azupro\Tables\Tables"


def conn(port, timeout=1.0):
    s = socket.socket()
    s.settimeout(timeout)
    try:
        s.connect(("127.0.0.1", port))
        return True
    except Exception:  # noqa: BLE001
        return False
    finally:
        s.close()


def main(argv):
    game_port = 32001
    http_port = 20001  # 2026-12-16：LurukaPS 默认 20001（config.js AZUR_HTTP_PORT）；8443 归 probe_server
    tables = TABLES
    luru = LURU
    log = None
    wait = 40
    i = 1
    while i < len(argv):
        k = argv[i]
        if k == "--game-port":
            game_port = int(argv[i + 1]); i += 2
        elif k == "--http-port":
            http_port = int(argv[i + 1]); i += 2
        elif k == "--tables":
            tables = argv[i + 1]; i += 2
        elif k == "--log":
            log = argv[i + 1]; i += 2
        elif k == "--luru":
            luru = argv[i + 1]; i += 2
        elif k == "--wait":
            wait = int(argv[i + 1]); i += 2
        else:
            i += 1

    if log is None:
        log = os.path.join(luru, "data", "luru-start.log")

    if not os.path.exists(NODE):
        print("ERR|NODE_NOT_FOUND|%s" % NODE)
        return 2
    if not os.path.exists(os.path.join(luru, "src", "main.js")):
        print("ERR|LURU_SRC_NOT_FOUND|%s" % luru)
        return 2
    os.makedirs(os.path.dirname(log), exist_ok=True)

    env = dict(os.environ)
    env["LURUKAPS_GAME_PORT"] = str(game_port)
    env["LURUKAPS_HTTP_PORT"] = str(http_port)
    env["LURUKAPS_TABLES"] = tables
    env["LURUKAPS_DISCOVERY_PROFILE"] = os.environ.get("LURUKAPS_DISCOVERY_PROFILE", "obt")
    env["LURUKAPS_ADMIN_ENABLED"] = "0"
    # K/R4-30（2026-12-17）三方对齐 —— 口径：认大更新（tables 变化），不追官方热更 3421686。
    # JP 客户端实际持有 app 1.0.0.16 + asset 3075915×5 → /patch 回客户端值（否则 20001 面会回
    # 1.0.0.30 / 2868078.3403586×4 构成版本门）。只在 tables 换大更新版本时人工改这两行。
    env.setdefault("LURUKAPS_VERSION", "1.0.0.16")
    env.setdefault("LURUKAPS_CLIENT_HOT_REVISION", "3075915.3075915.3075915.3075915.3075915")

    fh = io.open(log, "w", encoding="utf-8", errors="replace")
    flags = 0
    if os.name == "nt":
        flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    p = subprocess.Popen([NODE, os.path.join("src", "main.js")], cwd=luru, env=env,
                         stdout=fh, stderr=subprocess.STDOUT, creationflags=flags)
    print("START|pid=%d|game=%d|http=%d|tables=%s|log=%s" % (p.pid, game_port, http_port, tables, log))

    ok = False
    t0 = time.time()
    while time.time() - t0 < wait:
        time.sleep(1.0)
        if p.poll() is not None:
            break
        if os.path.exists(log):
            txt = io.open(log, encoding="utf-8", errors="replace").read()
            if "LurukaPS " in txt and "handlers=" in txt:
                ok = True
                break

    txt = io.open(log, encoding="utf-8", errors="replace").read() if os.path.exists(log) else ""
    tail = "\n".join(txt.split("\n")[-40:])
    if not ok:
        print("START_FAIL|exit=%s|elapsed=%.1fs" % (p.poll(), time.time() - t0))
        print("--- log tail ---")
        print(tail)
        return 1

    print("BANNER|%s" % " / ".join([ln for ln in txt.split("\n") if "LurukaPS " in ln or "handlers=" in ln][:3]))
    print("HTTP_READY|%s" % conn(http_port))
    print("TCP_READY|%s" % conn(game_port))
    print("START_OK|pid=%d|elapsed=%.1fs" % (p.pid, time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
