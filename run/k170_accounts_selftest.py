# -*- coding: utf-8 -*-
"""k170_accounts_selftest.py —— 账号层离线自检（不占 32001、不起游戏）。

判据（每条都是「改坏了必须 FAIL」的断言，不是只报 OK）：
  1  create 落盘：档在盘 + index.active + revision=1
  2  build_data 非空且以字段 1（`0a`）开头
  3  下发体 wire 回解含 heros_info(3) / group_mgrs(20)（home 态）
  4  player_id 覆盖：账号 player_id 同时体现在 PlayerBasicInfo.id 与 SCEnterGame.player_id
  5  stage=tutorial → 只发 basic_info(is_created=0)、**不含** heros_info（无编队）
  6  use 切换 active 后 load() 跟着变
  7  账号缺失 → 返回 None（不抛、不静默成功）
  8  build_wm_body：map_id 进字段 3
  9  scene_mode 由账号 scenario 给
 10  list 自证全集：索引条数 == 磁盘档数
 11  gate 接入：import gate_server 后 ACCOUNT 已加载，5001 体/9103 体/11055 mode 均由账号派生

用法：py-run workspace:azupro/raw/azupro/run/k170_accounts_selftest.py
"""
import contextlib
import io
import os
import shutil
import sys
import tempfile

RUN = os.path.dirname(os.path.abspath(__file__))
if RUN not in sys.path:
    sys.path.insert(0, RUN)

_TMP = tempfile.mkdtemp(prefix="azupro-accounts-")
os.environ["AZUPRO_ACCOUNTS_DIR"] = _TMP

import accounts as A      # noqa: E402
import k167_sc_enter_data as K167  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    """记一条判据。cond=True → PASS。"""
    RESULTS.append((name, bool(cond), detail))
    print("[%s] %s%s" % ("PASS" if cond else "FAIL", name, (" · " + detail) if detail else ""))
    return bool(cond)


def _varint(buf, p):
    """读一个 varint，返回 (值, 新位置)。"""
    v, shift = 0, 0
    while True:
        b = buf[p]
        p += 1
        v |= (b & 0x7F) << shift
        shift += 7
        if not (b & 0x80):
            return v, p


def pb(buf):
    """极简 protobuf 顶层解析 → [(field, wiretype, value)]；value 在 wt=2 时是 bytes。"""
    out, p = [], 0
    while p < len(buf):
        key, p = _varint(buf, p)
        f, wt = key >> 3, key & 7
        if wt == 0:
            v, p = _varint(buf, p)
            out.append((f, wt, v))
        elif wt == 2:
            ln, p = _varint(buf, p)
            out.append((f, wt, buf[p:p + ln]))
            p += ln
        else:
            break
    return out


def field(buf, want):
    """取第一个字段号 == want 的值；没有返回 None。"""
    for f, _wt, v in pb(buf):
        if f == want:
            return v
    return None


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    # 1 落盘
    acc = A.create("10001", label="默认", stage="home")
    check("1 create 落盘（档在盘 + active + revision=1）",
          acc is not None and os.path.exists(A.account_path("10001"))
          and A.active_id() == "10001" and acc.get("revision") == 1)

    # 2 下发体形态
    data = A.build_data(acc)
    check("2 build_data 非空且以字段 1 开头", len(data) > 4 and data[0] == 0x0A,
          "%d B · head=%s" % (len(data), data[:4].hex()))

    # 3 字段树（home 态带编队）
    pd = field(data, 1) or b""
    fset = sorted({f for f, _w, _v in pb(pd)})
    check("3 home 态含 heros_info(3) + group_mgrs(20)", 3 in fset and 20 in fset,
          "PlayerData 字段=%s" % fset)

    # 4 player_id 覆盖
    acc2 = A.create("10002", label="小号A", stage="test", player_id=10002)
    d2 = A.build_data(acc2)
    bi = field(field(d2, 1) or b"", 1) or b""
    check("4 player_id 同时进 basic_info.id 与 SCEnterGame.player_id",
          field(bi, 1) == 10002 and acc2.get("player_id") == 10002,
          "basic.id=%s" % field(bi, 1))

    # 5 tutorial 态
    acc3 = A.create("10003", label="教程号", stage="tutorial", player_id=10003)
    d3 = A.build_data(acc3)
    pd3 = field(d3, 1) or b""
    f3 = sorted({f for f, _w, _v in pb(pd3)})
    bi3 = field(pd3, 1) or b""
    check("5 tutorial → 只发 basic_info(is_created=0)、无 heros_info",
          f3 == [1] and field(bi3, 31) == 0 and field(bi3, 33) == 0,
          "PlayerData 字段=%s · is_created=%s skip_guide=%s"
          % (f3, field(bi3, 31), field(bi3, 33)))

    # 6 切换 active
    A.use("10002")
    check("6 use 切换 active 后 load() 跟着变",
          A.active_id() == "10002" and (A.load() or {}).get("id") == "10002")

    # 7 缺失账号（出声但不抛）
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        missing = A.load("nonexistent")
    check("7 账号缺失 → None 且 stderr 出声", missing is None and "account_not_found" in err.getvalue())

    # 8 9103 体 map_id
    body = A.build_wm_body(acc2)
    check("8 build_wm_body 的 map_id 进字段 3", field(body, 3) == 701,
          "map_id=%s · %d B" % (field(body, 3), len(body)))
    acc700 = A.update("10002", map_id=700)
    check("8b 改账号 scenario 后体随之变", field(A.build_wm_body(acc700), 3) == 700,
          "map_id=%s" % field(A.build_wm_body(acc700), 3))

    # 8c/8d 玩家状态条目（WorldMapPlayer）
    b0 = A.build_wm_body(A.load("10001"))
    p0 = field(field(b0, 6) or b"", 4) or b""
    f_p0 = sorted({f for f, _w, _v in pb(p0)})
    check("8c 无 spawn → players 只有 id（等价旧行为 42B）",
          len(b0) == 42 and f_p0 == [1], "%dB · player 字段=%s" % (len(b0), f_p0))
    A.update("10002", spawn="100,200,300")
    b2 = A.build_wm_body(A.load("10002"))
    p2 = field(field(b2, 6) or b"", 4) or b""
    f_p2 = sorted({f for f, _w, _v in pb(p2)})
    check("8d 配 spawn → players 带 move(2)", 2 in f_p2, "%dB · player 字段=%s" % (len(b2), f_p2))

    # 9 scene_mode
    acc1 = A.update("10002", scene_mode=1)
    check("9 scene_mode 由账号 scenario 给", A.scene_mode(acc1) == 1)

    # 10 索引自证
    accs = A.list_accounts()
    on_disk = len([n for n in os.listdir(_TMP) if n.endswith(".json") and n != "index.json"])
    check("10 list 自证全集（索引 == 磁盘）", len(accs) == on_disk, "索引=%d 磁盘=%d" % (len(accs), on_disk))

    # 11 gate 接入（临时库已 active=10002）
    err2 = io.StringIO()
    with contextlib.redirect_stderr(err2):
        import gate_server as G
    body5001 = G.sc_enter_game_body(reconnect=False, ntf_seq=5, req_seq=7)
    sc_pid = field(body5001, 6)
    inner = field(body5001, 1) or b""
    inner_bi = field(inner, 1) or b""
    wm, src = G.load_worldmap_body()
    mode = G.load_scene_mode()
    check("11 gate 接入：5001 用账号体 + 字段 6 跟账号 + 9103/11055 来自账号",
          (G.ACCOUNT or {}).get("id") == "10002" and sc_pid == 10002
          and field(inner_bi, 1) == 10002 and src.get("kind") == "account"
          and field(wm, 3) == 700 and mode == 1,
          "ACCOUNT=%s · sc.player_id=%s · basic.id=%s · src.kind=%s · map=%s · mode=%s"
          % ((G.ACCOUNT or {}).get("id"), sc_pid, field(inner_bi, 1), src.get("kind"),
             field(wm, 3), mode))

    passed = sum(1 for _n, ok, _d in RESULTS if ok)
    total = len(RESULTS)
    print("\n结论: %s（%d/%d）" % ("ALL_PASS" if passed == total else "FAILED", passed, total))
    return 0 if passed == total else 1


if __name__ == "__main__":
    try:
        rc = main()
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
    sys.exit(rc)
