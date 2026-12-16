# -*- coding: utf-8 -*-
"""一轮判据的机械统计（读客户端 MJLog，不猜测）：给本轮三条判据 + 若干旁证出计数。

判据（todo §三 #114）：
  ① 世界页：`ITag page=` 里出现非 `pagePlatformLogin` 的页名（世界页）；
  ② `sceneMode不存在id为N` 计数（基线 117 条/轮；mode 在表内则 0）；
  ③ `ProtoException` 计数（体被 protobuf 接受则 0）。

旁证：CutWorld / SceneReady / sceneLevels / tableExr / EnterSceneInternal / 进程退出迹象。

跑法：py-run workspace:azupro/raw/azupro/run/k162_judge.py [MJLog 绝对路径]
不给路径时取 PersistentDataPath/Log 下 ctime 最新的 MJLog。
"""
import os
import re
import sys
import time

LOG_DIR = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\PersistentDataPath\Log"


def latest_log():
    cand = []
    for n in os.listdir(LOG_DIR):
        if n.startswith("MJLog_") and n.endswith(".log"):
            p = os.path.join(LOG_DIR, n)
            cand.append((os.path.getctime(p), p))
    return max(cand)[1] if cand else None


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else latest_log()
    if not path or not os.path.exists(path):
        print("ERR|MJLOG_MISSING|%s" % path)
        return 2
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    print("MJLog: %s" % os.path.basename(path))
    print("  行数 %d · 大小 %.1f KB · ctime %s" %
          (len(lines), os.path.getsize(path) / 1024.0,
           time.strftime("%H:%M:%S", time.localtime(os.path.getctime(path)))))

    pages = []
    scene_mode = []
    proto_exc = []
    unpack_fail = []
    cutworld = []
    sceneready = []
    scene_levels = []
    table_exr = []
    enter_scene = []
    for i, ln in enumerate(lines, 1):
        if "ITag page=" in ln:
            m = re.search(r"page=([A-Za-z0-9_]+),\s*active=(\w+)", ln)
            pages.append((i, m.group(1) if m else "?", m.group(2) if m else "?", ln[:30]))
        if "sceneMode不存在id为" in ln:
            m = re.search(r"sceneMode不存在id为(\d+)", ln)
            scene_mode.append((i, m.group(1) if m else "?"))
        if "ProtoException" in ln:
            proto_exc.append((i, ln.strip()[:180]))
        if "UnPackPacket" in ln:
            unpack_fail.append(i)
        if "CutWorld(" in ln:
            cutworld.append(i)
        if "SceneReady" in ln:
            sceneready.append((i, ln.strip()[:140]))
        if "sceneLevels" in ln:
            scene_levels.append(i)
        if "tableExr.lua" in ln:
            table_exr.append(i)
        if "EnterSceneInternal" in ln:
            enter_scene.append(i)

    print("\n== 判据 ==")
    world_pages = [x for x in pages if x[1] != "pagePlatformLogin"]
    print("① ITag page= 共 %d 条；非 pagePlatformLogin = %d 条 %s"
          % (len(pages), len(world_pages), [x[1] for x in world_pages][:8]))
    for x in pages[:12]:
        print("    L%d page=%s active=%s" % (x[0], x[1], x[2]))
    ids = sorted(set(x[1] for x in scene_mode))
    print("② sceneMode不存在id为N = %d 条；出现的 id = %s" % (len(scene_mode), ids))
    for x in scene_mode[:6]:
        print("    L%d id=%s" % x)
    print("③ ProtoException = %d 条" % len(proto_exc))
    for x in proto_exc[:5]:
        print("    L%d %s" % x)

    print("\n== 旁证 ==")
    print("UnPackPacket 失败 = %d" % len(unpack_fail))
    print("CutWorld( 调用 = %d（含栈帧重复）" % len(cutworld))
    print("EnterSceneInternal 出现 = %d" % len(enter_scene))
    print("SceneReady = %d %s" % (len(sceneready), [x[1] for x in sceneready][:3]))
    print("sceneLevels 提及 = %d" % len(scene_levels))
    print("tableExr.lua 报错 = %d" % len(table_exr))

    print("\n== 尾部 20 行（原样）==")
    for ln in lines[-20:]:
        print(ln[:220])
    return 0


if __name__ == "__main__":
    sys.exit(main())
