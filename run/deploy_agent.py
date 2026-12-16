# -*- coding: utf-8 -*-
"""部署 agent（dwmapi.dll）：游戏未运行时把指定版本复制到游戏根，校验 SHA 并记台账。

为什么单独一个：产物有 v3–v8 八个版本、v5 与 v6 字节数完全相同（416,768），靠大小或文件名
判断「部署的是哪版」必错（见 `G-观测面.md` §五）。部署动作必须自带 SHA 核对与备份。

用法
  py-run workspace:azupro/raw/azupro/run/deploy_agent.py --ver v8 --dry      # 只报告，不动文件
  py-run workspace:azupro/raw/azupro/run/deploy_agent.py --ver v8            # 真部署（游戏须已退出）
  py-run workspace:azupro/raw/azupro/run/deploy_agent.py --ver v8 --game <游戏目录>   # 指定游戏目录（k343 setup 用）
  py-run workspace:azupro/raw/azupro/run/deploy_agent.py --restore           # 还原最近一次备份

判据（全部满足才算部署成功）
  ① 游戏进程不在（文件被映射时无法覆盖）
  ② 复制后 `game:.../dwmapi.dll` 的 SHA256 == `agent/dwmapi_mods_<ver>.dll`
  ③ 台账 `run/deploy_log.jsonl` 追加一行（ver / sha / size / ts / 操作者）
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

RUN = os.path.dirname(os.path.abspath(__file__))
AGENT_DIR = os.path.join(os.path.dirname(RUN), "agent")
GAME = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP"
TARGET = os.path.join(GAME, "dwmapi.dll")
LOG = os.path.join(RUN, "deploy_log.jsonl")
BAK_DIR = RUN


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


def game_running():
    try:
        r = subprocess.run(["C:\\Windows\\System32\\tasklist.exe", "/FI",
                            "IMAGENAME eq AzurPromiliaJP.exe"],
                           capture_output=True, timeout=25)
        out = (r.stdout or b"").decode("mbcs", "replace")
        return "AzurPromiliaJP.exe" in out
    except Exception:
        return True  # 查不到就当在跑，宁可拒绝


def record(obj):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    argv = [a.strip('"').strip("'") for a in argv]

    global GAME, TARGET
    ver = "v8"
    dry = "--dry" in argv
    restore = "--restore" in argv
    wait = 0
    game = None
    for i, a in enumerate(argv):
        if a == "--ver" and i + 1 < len(argv):
            ver = argv[i + 1]
        if a == "--wait" and i + 1 < len(argv):
            try:
                wait = int(argv[i + 1])
            except Exception:
                pass
        if a == "--game" and i + 1 < len(argv):
            game = argv[i + 1]

    if game:
        GAME = game
        TARGET = os.path.join(GAME, "dwmapi.dll")

    if restore:
        baks = sorted(n for n in os.listdir(BAK_DIR)
                      if n.startswith("dwmapi_deployed_") and n.endswith(".dll"))
        if not baks:
            print("ERR|NO_BACKUP|run/ 下没有 dwmapi_deployed_*.dll")
            return 1
        src = os.path.join(BAK_DIR, baks[-1])
        if game_running():
            print("BLOCK|GAME_RUNNING|游戏在跑，先退出")
            return 1
        if not dry:
            shutil.copy2(src, TARGET)
        h = sha256(TARGET) if not dry else sha256(src)
        print("OK|RESTORED|%s -> %s sha=%s" % (baks[-1], TARGET, h[:16]))
        if not dry:
            record({"op": "restore", "from": baks[-1], "sha": h,
                    "ts": time.strftime("%Y-%m-%d %H:%M:%S")})
        return 0

    src = os.path.join(AGENT_DIR, "dwmapi_mods_%s.dll" % ver)
    if not os.path.exists(src):
        print("ERR|SOURCE_MISSING|%s" % src)
        return 1
    src_sha = sha256(src)
    src_size = os.path.getsize(src)

    cur_sha = sha256(TARGET) if os.path.exists(TARGET) else ""
    print("目标 : %s" % ver)
    print("源    : %s · %d B · %s" % (os.path.basename(src), src_size, src_sha[:16]))
    print("现部署: %s" % (cur_sha[:16] if cur_sha else "（无）"))

    if cur_sha == src_sha:
        print("OK|ALREADY|已是目标版本，无需部署")
        return 0

    if wait:
        t_end = time.time() + wait
        shown = 0.0
        while time.time() < t_end and game_running():
            if time.time() - shown > 20:
                shown = time.time()
                print("等    : 游戏在跑，等它退出（剩余 %ds）" % int(t_end - time.time()))
            time.sleep(2.0)

    running = game_running()
    print("游戏  : %s" % ("在跑 → 拒绝部署（文件被映射无法覆盖）" if running else "未运行"))
    if running and not dry:
        print("BLOCK|GAME_RUNNING|先退出游戏（或等当前实验轮结束）")
        return 1

    if dry:
        print("DRY|OK|将备份 %s 并复制 %s" % ((cur_sha[:16] or "无"), src_sha[:16]))
        return 0

    if cur_sha:
        bak = os.path.join(BAK_DIR, "dwmapi_deployed_%s.dll"
                           % time.strftime("%Y%m%d_%H%M%S"))
        shutil.copy2(TARGET, bak)
        print("备份  : %s" % os.path.basename(bak))

    # 原子写：先落 .tmp 并校验，再同卷 replace——避免「目标已截断、源未写完」的半成品进游戏根
    tmp = TARGET + ".tmp"
    shutil.copy2(src, tmp)
    t_sha = sha256(tmp)
    if t_sha != src_sha:
        try:
            os.remove(tmp)
        except Exception:
            pass
        print("ERR|SHA_MISMATCH|临时副本 %s ≠ 源 %s（源可能正被重写，重编后再试）"
              % (t_sha[:16], src_sha[:16]))
        record({"op": "deploy_fail", "ver": ver, "tmp_sha": t_sha,
                "expect": src_sha, "ts": time.strftime("%Y-%m-%d %H:%M:%S")})
        return 1
    os.replace(tmp, TARGET)
    after = sha256(TARGET)
    ok = after == src_sha
    print("%s|SHA|%s" % ("OK" if ok else "ERR", after[:16]))
    record({"op": "deploy", "ver": ver, "sha": after, "size": src_size,
            "prev_sha": cur_sha, "ok": ok,
            "ts": time.strftime("%Y-%m-%d %H:%M:%S")})
    if not ok:
        print("ERR|SHA_MISMATCH|复制后哈希不符，检查是否有进程占用")
        return 1
    print("OK|DEPLOYED|%s → 下一次起游戏生效" % ver)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
