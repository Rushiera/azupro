# -*- coding: utf-8 -*-
"""k292_autobackup.py — 每 N 秒对 LurukaPS 存档做一次在线备份（常驻）。

⚠ 2026-12-12 09:47 已停用（进程 48588 已杀），被 `run/azur_backup.py` 取代：
  新件满足主理人同日三条口径（只在游戏在跑时拍 / 不设上限不删 / 存档+服务端码整体回滚），
  本件保留仅作历史（`data-backups/` 里它拍的 5 份 `azur-*.sqlite` **不删**）。
  本件原口径：`--every 180 --keep 40`（超过 40 份删最旧）。

为什么：剧情链 / 任务状态出问题时，最省事的处置是「整体回滚到某个时刻」；
前提是那个时刻的存档还在。SQLite 正在被 node 写，直接 copy 可能拿到半页数据，
所以用 SQLite 官方在线备份 API（`Connection.backup`）——读连接不受写事务阻塞。

用法（proc-start 常驻）：
  proc-start workspace:tools/bench/python/python.exe
    ["D:/Mau/WorkSpace/azupro/raw/azupro/run/k292_autobackup.py", "--every", "180", "--keep", "40"]

判据：
  - 备份目录出现 `azur-YYYYmmdd-HHMMSS.sqlite`，大小 ≈ 源文件
  - `autobackup.log` 每行 `TS|OK|size=<bytes>|file=<name>`（失败写 `ERR|...` 并保留上一份）
  - 启动即先备一份，之后每 --every 秒一次；超过 --keep 份时删最旧
"""
import argparse
import os
import sqlite3
import sys
import time
import traceback

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass

DB = r"D:/Mau/WorkSpace/azupro/raw/azupro/raw/external/LurukaPS-src/LurukaPS-main/data/azur.sqlite"
OUT = r"D:/Mau/WorkSpace/azupro/raw/azupro/data-backups"


def log(path, line):
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    print(line, flush=True)


def backup_once(src_path, out_dir, log_path):
    if not os.path.exists(src_path):
        log(log_path, "%s|ERR|db_not_found" % time.strftime("%Y-%m-%d %H:%M:%S"))
        return None
    stamp = time.strftime("%Y%m%d-%H%M%S")
    dst_path = os.path.join(out_dir, "azur-%s.sqlite" % stamp)
    if os.path.exists(dst_path):
        return dst_path
    try:
        src = sqlite3.connect("file:%s?mode=ro" % src_path.replace("\\", "/"), uri=True)
        dst = sqlite3.connect(dst_path)
        with dst:
            src.backup(dst)
        dst.close()
        src.close()
        size = os.path.getsize(dst_path)
        log(log_path, "%s|OK|size=%d|file=%s" % (time.strftime("%Y-%m-%d %H:%M:%S"), size, os.path.basename(dst_path)))
        return dst_path
    except Exception as error:  # noqa: BLE001
        log(log_path, "%s|ERR|%s|%s" % (time.strftime("%Y-%m-%d %H:%M:%S"), type(error).__name__, error))
        traceback.print_exc()
        return None


def prune(out_dir, keep, log_path):
    files = sorted(name for name in os.listdir(out_dir) if name.startswith("azur-") and name.endswith(".sqlite"))
    excess = files[:-keep] if len(files) > keep else []
    for name in excess:
        try:
            os.remove(os.path.join(out_dir, name))
        except OSError as error:  # noqa: BLE001
            log(log_path, "%s|PRUNE_ERR|%s|%s" % (time.strftime("%Y-%m-%d %H:%M:%S"), name, error))
    if excess:
        log(log_path, "%s|PRUNED|%d|kept=%d" % (time.strftime("%Y-%m-%d %H:%M:%S"), len(excess), keep))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=DB)
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--every", type=int, default=180)
    ap.add_argument("--keep", type=int, default=40)
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    log_path = os.path.join(args.out, "autobackup.log")
    log(log_path, "%s|START|every=%ds keep=%d db=%s" % (time.strftime("%Y-%m-%d %H:%M:%S"), args.every, args.keep, args.db))
    while True:
        started = time.time()
        backup_once(args.db, args.out, log_path)
        prune(args.out, args.keep, log_path)
        sleep_for = max(5.0, args.every - (time.time() - started))
        time.sleep(sleep_for)


if __name__ == "__main__":
    main()
