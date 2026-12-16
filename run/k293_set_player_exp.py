# -*- coding: utf-8 -*-
"""k293_set_player_exp.py — 直接改玩家等级经验（`players.state -> player.basic_info.exp`）。

为什么不用 GM：GM 只有 `level`（设等级并把 exp 归零），没有「设经验」；本项要的是
「等级保持、本级经验改成指定值」。

前置（硬）：**node 必须先停**（`store.js` 延迟 5 s 落盘 + 内存态权威），否则 5 s 内被覆盖。
    判据：32001 无监听（或 `--force` 显式跳过检查，仅在你确知 node 已退时用）。

用法：
  py-run workspace:azupro/raw/azupro/run/k293_set_player_exp.py --exp 4000            # dry
  py-run workspace:azupro/raw/azupro/run/k293_set_player_exp.py --exp 4000 --apply    # 落盘

判据：
  - 输出 `OLD|x -> NEW|y`、`LV|z`（等级不动）
  - apply 后读回 `READBACK|exp=4000`
  - 改前自动留档 `vendor-backup/pre-exp/azur.sqlite.<ts>`
"""
import argparse
import json
import os
import shutil
import socket
import sqlite3
import sys
import time

DB = r"D:/Mau/WorkSpace/azupro/raw/azupro/raw/external/LurukaPS-src/LurukaPS-main/data/azur.sqlite"
BK_DIR = r"D:/Mau/WorkSpace/azupro/raw/azupro/vendor-backup/pre-exp"


def port_busy(port=32001, host="127.0.0.1", timeout=0.6):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect((host, port))
        return True
    except Exception:
        return False
    finally:
        s.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", type=int, required=True)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--force", action="store_true", help="显式跳过 32001 占用检查")
    ap.add_argument("--account", type=int, default=1)
    a = ap.parse_args()

    if port_busy() and not a.force:
        print("ERR|NODE_RUNNING|32001 在听；先停 node（store.js 延迟 5 s 落盘，不停会覆盖）")
        return 3

    c = sqlite3.connect(DB, timeout=15)
    try:
        row = c.execute("SELECT state, revision FROM players WHERE account_id=?", (a.account,)).fetchone()
        if not row:
            print("ERR|PLAYER_NOT_FOUND|account=%s" % a.account)
            return 2
        raw, rev = row
        st = json.loads(raw if isinstance(raw, str) else raw.decode("utf-8"))
        bi = st["player"]["basic_info"]
        old = bi.get("exp")
        lv = bi.get("lv")
        print("OLD|%s -> NEW|%s|LV|%s|REV|%s|JSON_BYTES|%d"
              % (old, a.exp, lv, rev, len(raw if isinstance(raw, str) else raw.decode("utf-8"))))
        if old == a.exp:
            print("NOOP|already")
            return 0
        if not a.apply:
            print("DRY|would set exp=%s (lv 不动) · 落盘前留档 %s" % (a.exp, BK_DIR))
            return 0

        os.makedirs(BK_DIR, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        bak = os.path.join(BK_DIR, "azur.sqlite.%s" % stamp)
        shutil.copy2(DB, bak)
        print("BACKUP|%s" % bak)

        bi["exp"] = a.exp
        new_state = json.dumps(st, ensure_ascii=False, separators=(",", ":"))
        c.execute("UPDATE players SET state=?, revision=revision+1, updated_at=? WHERE account_id=?",
                  (new_state, int(time.time() * 1000), a.account))
        c.commit()
        print("WROTE|bytes=%d" % len(new_state))
    finally:
        c.close()

    c = sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True)
    try:
        st2 = json.loads(c.execute("SELECT state FROM players WHERE account_id=?", (a.account,)).fetchone()[0])
        print("READBACK|exp=%s|lv=%s|home_exp=%s"
              % (st2["player"]["basic_info"].get("exp"),
                 st2["player"]["basic_info"].get("lv"),
                 (st2.get("home") or {}).get("exp")))
    finally:
        c.close()
    print("NEXT|重启服务端：py-run run/k232_luru_start.py --http-port 20001；她重连后看主界面经验")
    return 0


if __name__ == "__main__":
    sys.exit(main())
