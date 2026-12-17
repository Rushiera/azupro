#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""azur_backup.py — azupro 存档 + 服务端源码定时快照（内容寻址 · 一键整体回滚）

背景（2026-12-12 主理人指令）：
    上一轮改 LurukaPS（任务链五层修法）时「改完才备份」，导致备份目录里是改后版本、
    无法回滚，最后靠手删代码段落 + 改 DB 收场。从此：**每 3 分钟一份快照，随时整体回滚**。

快照面（两件，缺一不可）：
    1. 存档     `LurukaPS/data/azur.sqlite`（smith 热备：sqlite3 backup API，失败退化为 db+wal+shm 复制）
    2. 服务端码 `LurukaPS/src` + `LurukaPS/configs`（内容寻址 tar.gz，树哈希不变则复用）

存储形态（内容寻址，重复内容不占第二份盘）：
    backups/objects/<sha>.db        存档对象
    backups/objects/<sha>.tree.tgz  源码树对象
    backups/snapshots/<ts>/meta.json  一次快照 = 两条指针 + 元数据（revision / map / tasks）

常用命令：
    py-run workspace:azupro/raw/azupro/run/azur_backup.py --once            # 手动拍一份
    py-run workspace:azupro/raw/azupro/run/azur_backup.py --period 180      # 常驻（默认 180 s）
    py-run workspace:azupro/raw/azupro/run/azur_backup.py --status          # 守护是否还活着
    py-run workspace:azupro/raw/azupro/run/azur_backup.py --list            # 快照清单
    py-run workspace:azupro/raw/azupro/run/azur_backup.py --restore latest  # 回滚演练（dry）
    py-run workspace:azupro/raw/azupro/run/azur_backup.py --restore <ts> --apply [--force-stop]

回滚纪律：
    · 默认 dry，只打印计划；`--apply` 才动盘。
    · 动盘前先把现役存进 `vendor-backup/pre-restore-<ts>/`（回滚也可再回滚）。
    · 32001 上 node 在跑时拒绝恢复（快照会错位）：加 `--force-stop` 显式授权停 node。
    · **不动作战游戏进程**（杀 node 只杀 node）。

触发面与保留（2026-12-12 主理人定调）：
    · **只在游戏进程在跑时**每 180 s 拍一份（`tasklist` 判 `AzurPromiliaJP.exe`）；游戏不在跑 → 不拍（守护继续空转等下次进游戏）
    · **不设保留上限、不自动删除**——历史快照全留；盘变大由人后续单独处置
    · `--gc` 仅作手动诊断（默认只报数，`--apply` 才删）；守护永不调用它
"""

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import tarfile
import time

ROOT = r"D:\Mau\WorkSpace\azupro\raw\azupro"
# 2026-12-17 修：主仓换 workspace:azupro（Rushiera/LurukaPS fork）；旧 LURU 指向 raw/external/LurukaPS-src（8.48 MB 旧库）
MAIN = os.path.dirname(os.path.dirname(ROOT))
LURU = MAIN
DB = os.path.join(LURU, "data", "azur.sqlite")
DATA_DIR = os.path.join(LURU, "data")
TREE_DIRS = [("src", os.path.join(LURU, "src")), ("configs", os.path.join(LURU, "configs"))]
BK = os.path.join(ROOT, "backups")
OBJ = os.path.join(BK, "objects")
SNAPDIR = os.path.join(BK, "snapshots")
DAEMON_LOG = os.path.join(BK, "daemon.log")
PRE_RESTORE = os.path.join(ROOT, "vendor-backup")

PERIOD_DEFAULT = 180
MAX_RECENT = 40
HOURLY_KEEP = 24
MAX_TOTAL = 200
STALE_FACTOR = 4          # status：最新快照距今 > period*4 视为停摆

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
except Exception:
    pass


# ---------------------------------------------------------------- 基础工具

def ts_now():
    return time.strftime("%Y%m%d-%H%M%S")


def sha256_file(path, bufsize=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(bufsize)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def ensure_dirs():
    for d in (BK, OBJ, SNAPDIR):
        os.makedirs(d, exist_ok=True)


def log(line):
    """daemon.log（UTF-8，追加）——脚本 stdout 只出 ASCII 标记，中文只进文件。"""
    ensure_dirs()
    with open(DAEMON_LOG, "a", encoding="utf-8") as f:
        f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), line))


def port_busy(port, host="127.0.0.1", timeout=0.6):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect((host, port))
        return True
    except Exception:
        return False
    finally:
        s.close()


def game_running():
    """游戏进程在不在（判据 = tasklist 有 AzurPromiliaJP.exe；与 round.py status 同源）。"""
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq AzurPromiliaJP.exe", "/NH"],
                             capture_output=True, text=True, timeout=15, errors="replace").stdout
        return "AzurPromiliaJP.exe" in out
    except Exception:
        return False


HB = os.path.join(BK, "heartbeat.json")


def write_heartbeat(running, last, n):
    rec = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "epoch": int(time.time()),
           "pid": os.getpid(), "state": "backing" if running else "waiting_game",
           "game_running": bool(running), "snap_count": n,
           "last_snap_epoch": int(last) if last else None}
    try:
        ensure_dirs()
        tmp = HB + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False)
        os.replace(tmp, HB)
    except Exception:
        pass


def read_heartbeat():
    try:
        with open(HB, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


# ---------------------------------------------------------------- 存档热备

def db_snapshot(dest_path):
    """一致性备份：优先 sqlite3 backup API；失败退化为 db(+wal/shm) 复制。

    返回 (method, ok, note)
    """
    src_uri = "file:%s?mode=ro" % DB.replace("\\", "/").replace("?", "%3f")
    tmp = dest_path + ".tmp"
    try:
        if os.path.exists(tmp):
            os.remove(tmp)
        src = sqlite3.connect(src_uri, uri=True, timeout=15)
        dst = sqlite3.connect(tmp)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        os.replace(tmp, dest_path)
        return ("sqlite_backup", True, "")
    except Exception as e:  # 退化路径
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass
        try:
            shutil.copy2(DB, dest_path)
            side = []
            for suf in ("-wal", "-shm"):
                p = DB + suf
                if os.path.exists(p):
                    shutil.copy2(p, dest_path + suf)
                    side.append(suf)
            return ("file_copy", True, "backup_api_failed:%s side=%s" % (type(e).__name__, ",".join(side) or "-"))
        except Exception as e2:
            return ("failed", False, "%s / %s" % (e, e2))


def db_meta(path):
    """从一份（备份）db 里读玩家态摘要；任何异常都吞掉并标 null——不阻塞快照。"""
    out = {"revision": None, "map_id": None, "point_id": None,
           "tasks": None, "world_objects": None, "tables": None}
    try:
        c = sqlite3.connect("file:%s?mode=ro" % path.replace("\\", "/"), uri=True, timeout=10)
        try:
            names = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]
            out["tables"] = len(names)
            if "players" in names:
                cols = [r[1] for r in c.execute("PRAGMA table_info(players)")]
                # revision 是独立列（不在 state JSON 里）
                if "revision" in cols:
                    try:
                        out["revision"] = c.execute("SELECT revision FROM players LIMIT 1").fetchone()[0]
                    except Exception:
                        pass
                if "updated_at" in cols:
                    try:
                        out["updated_at"] = c.execute("SELECT updated_at FROM players LIMIT 1").fetchone()[0]
                    except Exception:
                        pass
                sel = "state" if "state" in cols else (cols[0] if cols else None)
                if sel:
                    row = c.execute("SELECT %s FROM players LIMIT 1" % sel).fetchone()
                    if row and row[0]:
                        st = row[0]
                        if isinstance(st, (bytes, bytearray)):
                            st = st.decode("utf-8", "replace")
                        if isinstance(st, str) and st.strip().startswith("{"):
                            j = json.loads(st)
                            if j.get("revision") is not None:
                                out["revision"] = j.get("revision")
                            w = j.get("world") or {}
                            out["map_id"] = w.get("map_id")
                            out["point_id"] = w.get("point_id")
                            out["tasks"] = len(j.get("tasks") or [])
                            out["world_objects"] = len(j.get("worldObjects") or {})
        finally:
            c.close()
    except Exception as e:
        out["error"] = "%s: %s" % (type(e).__name__, e)
    return out


# ---------------------------------------------------------------- 源码树

def tree_manifest():
    items = []
    for tag, base in TREE_DIRS:
        if not os.path.isdir(base):
            continue
        for dp, _dn, fns in os.walk(base):
            for fn in fns:
                full = os.path.join(dp, fn)
                try:
                    st = os.stat(full)
                except OSError:
                    continue
                rel = os.path.relpath(full, LURU).replace("\\", "/")
                items.append([rel, st.st_size, sha256_file(full)])
    items.sort()
    h = hashlib.sha256()
    for rel, size, sh in items:
        h.update(("%s\x00%d\x00%s\n" % (rel, size, sh)).encode("utf-8"))
    return h.hexdigest(), len(items)


def tree_pack(sha):
    """打 src+configs 的 tgz（内容寻址，已存在则跳过）。返回对象路径。"""
    dest = os.path.join(OBJ, sha + ".tree.tgz")
    if os.path.exists(dest):
        return dest, True
    tmp = dest + ".tmp"
    with tarfile.open(tmp, "w:gz", compresslevel=6) as tf:
        for tag, base in TREE_DIRS:
            if os.path.isdir(base):
                tf.add(base, arcname=tag)
    os.replace(tmp, dest)
    return dest, False


def tree_restore(tgz, dest_pre=None):
    """把 tgz 解回 LURU（覆盖 src / configs）。dest_pre 给现役留档目录。"""
    note = ""
    if dest_pre:
        os.makedirs(dest_pre, exist_ok=True)
        for tag, base in TREE_DIRS:
            if os.path.isdir(base):
                dst = os.path.join(dest_pre, tag)
                if os.path.exists(dst):
                    shutil.rmtree(dst, ignore_errors=True)
                shutil.copytree(base, dst)
        note = "pre_restore=%s" % dest_pre
    with tarfile.open(tgz, "r:gz") as tf:
        members = [m for m in tf.getmembers()
                   if m.name in ("src", "configs") or m.name.startswith(("src/", "configs/"))]
        for tag, base in TREE_DIRS:
            if os.path.isdir(base):
                shutil.rmtree(base, ignore_errors=True)
        tf.extractall(path=LURU, members=members)
    return note


# ---------------------------------------------------------------- 快照

def take_snapshot(period=PERIOD_DEFAULT, quiet=False):
    ensure_dirs()
    t0 = time.time()
    ts = ts_now()
    snapdir = os.path.join(SNAPDIR, ts)
    os.makedirs(snapdir, exist_ok=True)

    # 1) 存档
    tmp_db = os.path.join(snapdir, "azur.sqlite.tmp")
    method, ok, note = db_snapshot(tmp_db)
    if not ok:
        log("SNAP_FAIL db method=%s note=%s" % (method, note))
        print("ERR|DB_SNAPSHOT_FAILED|%s|%s" % (method, note))
        shutil.rmtree(snapdir, ignore_errors=True)
        return None
    meta = db_meta(tmp_db)
    db_sha = sha256_file(tmp_db)
    db_size = os.path.getsize(tmp_db)
    db_obj = os.path.join(OBJ, db_sha + ".db")
    if os.path.exists(db_obj):
        os.remove(tmp_db)
    else:
        os.replace(tmp_db, db_obj)
    for suf in ("-wal", "-shm"):           # 退化路径的旁带
        p = tmp_db + suf
        if os.path.exists(p):
            os.replace(p, os.path.join(OBJ, db_sha + ".db" + suf))

    # 2) 源码树
    tree_sha, tree_files = tree_manifest()
    tree_obj, reused = tree_pack(tree_sha)

    rec = {
        "ts": ts,
        "epoch": int(time.time()),
        "period": period,
        "db": {"sha256": db_sha, "size": db_size, "method": method, "note": note},
        "tree": {"sha256": tree_sha, "files": tree_files, "reused": reused},
        "state": meta,
        "elapsed_ms": int((time.time() - t0) * 1000),
        "port32001": port_busy(32001),
    }
    with open(os.path.join(snapdir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)

    line = ("SNAP|%s|rev=%s|map=%s|tasks=%s|db=%d|tree=%s|%dms|node=%s"
            % (ts, meta.get("revision"), meta.get("map_id"), meta.get("tasks"),
               db_size, tree_sha[:8], rec["elapsed_ms"], "up" if rec["port32001"] else "down"))
    log(line)
    if not quiet:
        print(line)
    return rec


def load_snapshots():
    out = []
    if not os.path.isdir(SNAPDIR):
        return out
    for name in sorted(os.listdir(SNAPDIR)):
        p = os.path.join(SNAPDIR, name, "meta.json")
        if not os.path.exists(p):
            continue
        try:
            with open(p, encoding="utf-8") as f:
                r = json.load(f)
            r["_dir"] = os.path.join(SNAPDIR, name)
            out.append(r)
        except Exception as e:
            print("WARN|BAD_META|%s|%s" % (name, e))
    return out


def pick_keep(snaps):
    """保留集：最近 MAX_RECENT + 每小时首份 HOURLY_KEEP。返回 (keep_ts_set, drop_list)"""
    snaps = sorted(snaps, key=lambda r: r["ts"])
    keep = set()
    for r in snaps[-MAX_RECENT:]:
        keep.add(r["ts"])
    hourly = {}
    for r in snaps:
        hh = r["ts"][:11]        # YYYYMMDD-HH
        hourly.setdefault(hh, []).append(r)
    hours = sorted(hourly.keys())[-HOURLY_KEEP:]
    for hh in hours:
        keep.add(hourly[hh][0]["ts"])
    if len(snaps) > MAX_TOTAL:
        for r in snaps[len(snaps) - MAX_TOTAL:]:
            keep.add(r["ts"])
    drop = [r for r in snaps if r["ts"] not in keep]
    return keep, drop


def gc(apply=False):
    snaps = load_snapshots()
    keep, drop = pick_keep(snaps)
    for r in drop:
        if apply:
            shutil.rmtree(r["_dir"], ignore_errors=True)
    # objects：只留被保留快照引用的
    used = set()
    for r in snaps:
        if r["ts"] in keep:
            used.add(r["db"]["sha256"])
            used.add(r["tree"]["sha256"])
    orphans = []
    if os.path.isdir(OBJ):
        for fn in os.listdir(OBJ):
            m = re.match(r"^([0-9a-f]{64})\.(db|tree\.tgz)(-wal|-shm)?$", fn)
            if not m or m.group(1) not in used:
                orphans.append(fn)
    if apply:
        for fn in orphans:
            try:
                os.remove(os.path.join(OBJ, fn))
            except OSError:
                pass
    print("GC|keep=%d|drop=%d|objects_orphan=%d|apply=%s"
          % (len(keep), len(drop), len(orphans), apply))
    print("GC|WARN|retention_disabled_by_owner|默认不要删；--apply 才会真删（主理人 2026-12-12：不设上限、不自动删）")
    if drop:
        print("GC|drop_ts=%s" % ",".join(r["ts"] for r in drop[:20]))
    return len(drop), len(orphans)


# ---------------------------------------------------------------- 查询

def cmd_list(limit=20):
    snaps = load_snapshots()
    print("LIST|total=%d" % len(snaps))
    print("ts | rev | map | point | tasks | objs | db_bytes | tree | node | age_min")
    for r in snaps[-limit:]:
        st = r.get("state") or {}
        age = (time.time() - r.get("epoch", 0)) / 60.0
        print("%s | %s | %s | %s | %s | %s | %d | %s | %s | %.0f"
              % (r["ts"], st.get("revision"), st.get("map_id"), st.get("point_id"),
                 st.get("tasks"), st.get("world_objects"), r["db"]["size"],
                 r["tree"]["sha256"][:8], "up" if r.get("port32001") else "down", age))


def dir_bytes(path):
    total = 0
    n = 0
    for dp, _dn, fns in os.walk(path):
        for fn in fns:
            try:
                total += os.path.getsize(os.path.join(dp, fn))
            except OSError:
                pass
            n += 1
    return total, n


def cmd_status(period=PERIOD_DEFAULT):
    snaps = load_snapshots()
    hb = read_heartbeat()
    size, files = dir_bytes(BK) if os.path.isdir(BK) else (0, 0)
    game = game_running()
    why = []
    if not snaps:
        print("STATUS|NO_SNAPSHOT|dir=%s|game=%s" % (BK, "running" if game else "absent"))
        return 1
    last = snaps[-1]
    age = time.time() - last.get("epoch", 0)
    hb_age = (time.time() - hb["epoch"]) if hb else None
    daemon_alive = bool(hb and hb_age is not None and hb_age <= 90)
    if not daemon_alive:
        why.append("daemon_dead" if hb else "no_heartbeat")
    if game and age > period * STALE_FACTOR:
        why.append("game_running_but_snapshot_stale")
    print("STATUS|snapshots=%d|latest=%s|age_s=%d|game=%s|daemon=%s|state=%s|hb_age_s=%s"
          % (len(snaps), last["ts"], age, "running" if game else "absent",
             "alive" if daemon_alive else "dead",
             (hb or {}).get("state", "-"),
             "%.0f" % hb_age if hb_age is not None else "-"))
    print("STATUS|rev=%s|map=%s|point=%s|tasks=%s|tree=%s|disk_mb=%.1f|files=%d"
          % ((last.get("state") or {}).get("revision"), (last.get("state") or {}).get("map_id"),
             (last.get("state") or {}).get("point_id"), (last.get("state") or {}).get("tasks"),
             last["tree"]["sha256"][:8], size / 1048576.0, files))
    print("STATUS|dir=%s|daemon_log=%s|why=%s" % (BK, DAEMON_LOG, ",".join(why) or "ok"))
    return 0 if not why else 2


def resolve(target):
    snaps = load_snapshots()
    if not snaps:
        return None
    if target in ("latest", "last"):
        return snaps[-1]
    hit = [r for r in snaps if r["ts"] == target]
    if hit:
        return hit[0]
    pref = [r for r in snaps if r["ts"].startswith(target)]
    if len(pref) == 1:
        return pref[0]
    return None


# ---------------------------------------------------------------- 回滚

def kill_port_32001():
    """只杀监听 32001 的 node（不碰游戏 / udp_sink UDP）。返回 (ok, info)"""
    try:
        out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True,
                             text=True, timeout=20, errors="replace").stdout
    except Exception as e:
        return False, "netstat_failed:%s" % e
    pids = set()
    for line in out.splitlines():
        if ":32001" in line and "LISTENING" in line.upper():
            parts = line.split()
            if parts and parts[-1].isdigit():
                pids.add(parts[-1])
    if not pids:
        return True, "no_listener"
    info = []
    for pid in pids:
        try:
            subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True,
                           text=True, timeout=20, errors="replace")
            info.append(pid)
        except Exception as e:
            return False, "taskkill_failed:%s:%s" % (pid, e)
    time.sleep(1.0)
    return (not port_busy(32001)), "killed=%s" % ",".join(info)


def cmd_restore(target, apply=False, force_stop=False):
    rec = resolve(target)
    if not rec:
        print("ERR|SNAPSHOT_NOT_FOUND|%s" % target)
        return 2
    st = rec.get("state") or {}
    db_obj = os.path.join(OBJ, rec["db"]["sha256"] + ".db")
    tree_obj = os.path.join(OBJ, rec["tree"]["sha256"] + ".tree.tgz")
    print("RESTORE|target=%s|rev=%s|map=%s|point=%s|tasks=%s|db=%s|tree=%s"
          % (rec["ts"], st.get("revision"), st.get("map_id"), st.get("point_id"),
             st.get("tasks"), rec["db"]["sha256"][:8], rec["tree"]["sha256"][:8]))
    miss = [p for p in (db_obj, tree_obj) if not os.path.exists(p)]
    if miss:
        print("ERR|OBJECT_MISSING|%s" % ",".join(miss))
        return 3
    # 现役对比
    cur_db_sha = sha256_file(DB) if os.path.exists(DB) else None
    cur_tree_sha, cur_files = tree_manifest()
    print("RESTORE|current_db=%s|current_tree=%s|files=%d"
          % ((cur_db_sha or "-")[:8], cur_tree_sha[:8], cur_files))
    if cur_db_sha == rec["db"]["sha256"] and cur_tree_sha == rec["tree"]["sha256"]:
        print("RESTORE|NOOP|already_at_target")
        return 0
    if not apply:
        print("RESTORE|DRY|would: stop_node? -> restore db (%d B) + tree (%d files) -> restart k232"
              % (rec["db"]["size"], rec["tree"]["files"]))
        print("RESTORE|DRY|hint: --apply 才动盘；node 在跑需 --force-stop")
        return 0

    # node 在跑 → 拒绝（除非显式授权）
    if port_busy(32001):
        if not force_stop:
            print("ERR|NODE_RUNNING|32001 在听；先 `proc-stop <pid>` 或在命令后加 --force-stop")
            return 4
        ok, info = kill_port_32001()
        print("RESTORE|stop_node|ok=%s|%s" % (ok, info))
        if not ok:
            return 5

    stamp = ts_now()
    pre = os.path.join(PRE_RESTORE, "pre-restore-" + stamp)
    os.makedirs(pre, exist_ok=True)
    if os.path.exists(DB):
        shutil.copy2(DB, os.path.join(pre, "azur.sqlite"))
        for suf in ("-wal", "-shm"):
            if os.path.exists(DB + suf):
                shutil.copy2(DB + suf, os.path.join(pre, "azur.sqlite" + suf))
    note = tree_restore(tree_obj, dest_pre=pre)
    # 存档：先落临时再替换，旁带（-wal/-shm）清掉
    tmp = DB + ".restore.tmp"
    shutil.copy2(db_obj, tmp)
    for suf in ("-wal", "-shm"):
        if os.path.exists(DB + suf):
            os.remove(DB + suf)
    os.replace(tmp, DB)

    # 校验
    new_db = sha256_file(DB)
    new_tree, _n = tree_manifest()
    ok_db = new_db == rec["db"]["sha256"]
    ok_tree = new_tree == rec["tree"]["sha256"]
    print("RESTORE|APPLIED|db_sha_match=%s|tree_sha_match=%s|pre=%s|%s"
          % (ok_db, ok_tree, pre, note))
    log("RESTORE ts=%s db_ok=%s tree_ok=%s pre=%s" % (rec["ts"], ok_db, ok_tree, pre))
    print("RESTORE|NEXT|重启服务端：py-run run/k232_luru_start.py --http-port 20001")
    return 0 if (ok_db and ok_tree) else 6


# ---------------------------------------------------------------- 守护

def cmd_daemon(period=PERIOD_DEFAULT, tick=5):
    """守护：**只在游戏进程在跑时**按 period 拍快照；不删除任何历史快照。"""
    ensure_dirs()
    log("DAEMON_START period=%s tick=%s pid=%d (game-gated, no-retention)" % (period, tick, os.getpid()))
    print("DAEMON|start|period=%ds|tick=%ds|gate=game_running|retention=none|dir=%s" % (period, tick, BK))
    n = 0
    last = 0.0
    hb_last = 0.0
    fails = 0
    while True:
        try:
            now = time.time()
            running = game_running()
            if now - hb_last >= 30:
                write_heartbeat(running, last, n)
                hb_last = now
            if running and (now - last) >= period:
                if last == 0.0:
                    log("GAME_DETECTED first_snapshot")
                r = take_snapshot(period=period)
                if r:
                    n += 1
                    last = time.time()
                    fails = 0
            time.sleep(tick)
        except KeyboardInterrupt:
            log("DAEMON_STOP pid=%d after=%d" % (os.getpid(), n))
            print("DAEMON|stop|after=%d" % n)
            return 0
        except BaseException as e:
            # 2026-12-14 结构补偿（三次静默死亡：12-12 12:27 16h / 12-13 20.5h / 本次 10.2h）：
            # 任何异常一律记录 + 退避重试，绝不静默退出
            fails += 1
            import traceback
            log("DAEMON_CRASH pid=%d n=%d fails=%d err=%r" % (os.getpid(), n, fails, e))
            log("DAEMON_TRACE " + traceback.format_exc().replace("\n", " | ")[:2000])
            print("DAEMON|crash|fails=%d|err=%r" % (fails, e))
            time.sleep(min(60.0, float(tick) * (2 ** min(fails, 5))))


# ---------------------------------------------------------------- 看门狗

def heartbeat_age():
    rec = read_heartbeat()
    if not rec or not rec.get("epoch"):
        return None
    return max(0, int(time.time()) - int(rec["epoch"]))


def cmd_supervise(period=PERIOD_DEFAULT, hb_stale=900, wait_s=30):
    """看门狗：把 `--daemon` 当子进程拉起，子进程退出 / 心跳停摆即重启。

    为什么需要（2026-12-14）：子进程三次静默死亡（12-12 12:27 空窗 16 h · 12-13 空窗 20.5 h ·
    12-14 空窗 10.2 h），每次都只有 `--status` 才发现。命令级补偿：
      · 子进程退出 → 立即记 SUPERVISE_CHILD_EXIT 并 5 s 后重拉；
      · 子进程活着但心跳 > hb_stale（默认 900 s）→ 判挂起，杀掉重拉。
    心跳只由子进程写，所以「子进程卡在 sqlite / tasklist」这类不退出也不干活的情况也能被抓到。
    """
    ensure_dirs()
    log("SUPERVISE_START period=%s hb_stale=%s pid=%d" % (period, hb_stale, os.getpid()))
    print("SUPERVISE|start|period=%ds|hb_stale=%ds|pid=%d" % (period, hb_stale, os.getpid()))
    me = os.path.abspath(__file__)
    while True:
        child = subprocess.Popen([sys.executable, me, "--daemon", "--period", str(period)])
        log("SUPERVISE_CHILD pid=%d period=%s" % (child.pid, period))
        print("SUPERVISE|child|pid=%d" % child.pid)
        started = time.time()
        while True:
            time.sleep(wait_s)
            rc = child.poll()
            if rc is not None:
                log("SUPERVISE_CHILD_EXIT pid=%d rc=%s age=%ds" % (child.pid, rc, int(time.time() - started)))
                print("SUPERVISE|child_exit|rc=%s|age=%ds" % (rc, int(time.time() - started)))
                break
            age = heartbeat_age()
            if age is not None and age > hb_stale:
                log("SUPERVISE_HUNG pid=%d hb_age=%ds -> kill+restart" % (child.pid, age))
                print("SUPERVISE|hung|hb_age=%ds|restart" % age)
                try:
                    child.kill()
                    child.wait(timeout=10)
                except Exception as e:
                    log("SUPERVISE_KILL_FAIL %r" % (e,))
                break
        time.sleep(5)


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", help="拍一份快照后退出")
    ap.add_argument("--period", type=int, default=PERIOD_DEFAULT, help="守护间隔秒（默认 180）")
    ap.add_argument("--daemon", action="store_true", help="常驻（同 --period，默认模式）")
    ap.add_argument("--supervise", action="store_true", help="看门狗：拉起并看住 --daemon 子进程（退出/心跳停摆即重启）")
    ap.add_argument("--hb-stale", type=int, default=900, help="看门狗判挂起的心跳阈值秒（默认 900）")
    ap.add_argument("--list", action="store_true", help="列最近快照")
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--status", action="store_true", help="守护存活 / 最新快照")
    ap.add_argument("--gc", action="store_true", help="清理（不加 --apply 只报数）")
    ap.add_argument("--restore", metavar="TS", help="回滚到某快照（ts 前缀 / latest）")
    ap.add_argument("--apply", action="store_true", help="回滚 / GC 真动盘")
    ap.add_argument("--force-stop", action="store_true", help="回滚时允许停 32001 上的 node")
    a = ap.parse_args()

    if a.status:
        return cmd_status(a.period)
    if a.list:
        return cmd_list(a.limit)
    if a.gc:
        gc(apply=a.apply)
        return 0
    if a.restore:
        return cmd_restore(a.restore, apply=a.apply, force_stop=a.force_stop)
    if a.once:
        r = take_snapshot(period=a.period)
        return 0 if r else 1
    if a.supervise:
        return cmd_supervise(a.period, hb_stale=a.hb_stale)
    return cmd_daemon(a.period)


if __name__ == "__main__":
    sys.exit(main())
