# -*- coding: utf-8 -*-
"""k172_pos_from_log.py —— 从 gate 日志里取客户端上报的真实坐标（不靠截图、不靠手拍）。

原理（proto 实读 `WorldMap.proto:1130` + `CommonMsg.proto:758/699`）：
  msgId 11073 = StateUpdate
    f1 move_msg(MoveMsg)   → f1 move[]  → MoveItem{ f1 info(MoveInfo), f2 uuid }
    f2 attribute_list      → 里面是状态串（`SwimingStart` 等）
  MoveInfo = { f1 pos(Position{sint32 x=1,y=2,z=3}), f2 move_status, f3 angle, f4 area_id, ... }

judgment：
  ① 有 `pos` 的 11073 条数 → 客户端确实在上报坐标（0 = 该轮没上报，不能说"取不到"）
  ② 输出的 x/y/z/area_id 来自日志原文（不是猜的）；喂给 `accounts.py set <id> spawn=x,y,z`

用法：
  py-run workspace:azupro/raw/azupro/run/k172_pos_from_log.py run/gate_k170_account2.jsonl
  py-run workspace:azupro/raw/azupro/run/k172_pos_from_log.py <log> --last 5
  py-run workspace:azupro/raw/azupro/run/k172_pos_from_log.py <log> --cmd        # 直接打印 accounts set 命令
"""
import json
import os
import sys


def varint(buf, p):
    v, shift = 0, 0
    while True:
        b = buf[p]
        p += 1
        v |= (b & 0x7F) << shift
        shift += 7
        if not (b & 0x80):
            return v, p


def fields(buf, stop_after=64):
    """顶层 protobuf 解析（只读 wire，不建 schema）。"""
    out, p, n = [], 0, 0
    while p < len(buf) and n < stop_after:
        try:
            key, p = varint(buf, p)
        except IndexError:
            break
        f, wt = key >> 3, key & 7
        if wt == 0:
            v, p = varint(buf, p)
            out.append((f, wt, v))
        elif wt == 2:
            ln, p = varint(buf, p)
            out.append((f, wt, buf[p:p + ln]))
            p += ln
        elif wt == 5:
            out.append((f, wt, buf[p:p + 4]))
            p += 4
        elif wt == 1:
            out.append((f, wt, buf[p:p + 8]))
            p += 8
        else:
            break
        n += 1
    return out


def first(buf, want):
    for f, wt, v in fields(buf):
        if f == want:
            return (wt, v)
    return None


def zz(v):
    """zigzag 解码（sint32）。"""
    return (v >> 1) ^ -(v & 1)


def parse_11073(body):
    """StateUpdate → [{map_id, pos(x,y,z), area_id, move_status, angle}]（每项一条上报）。"""
    out = []
    mv = first(body, 1)
    if not mv or mv[0] != 2:
        return out
    mm = mv[1]                       # MoveMsg
    map_id = first(mm, 2)
    map_id = map_id[1] if map_id and map_id[0] == 0 else None
    for fi, wt, item in fields(mm):
        if fi != 1 or wt != 2:       # MoveItem
            continue
        info = first(item, 1)
        if not info or info[0] != 2:
            continue
        mov = info[1]                # MoveInfo
        rec = {"map_id": map_id, "pos": None, "area_id": None, "move_status": None, "angle": None}
        for gf, gwt, gv in fields(mov):
            if gf == 1 and gwt == 2:   # Position
                ax, ay, az = None, None, None
                for pf, _pwt, pv in fields(gv):
                    if pf == 1:
                        ax = zz(pv)
                    elif pf == 2:
                        ay = zz(pv)
                    elif pf == 3:
                        az = zz(pv)
                rec["pos"] = (ax, ay, az)
            elif gf == 2 and gwt == 0:
                rec["move_status"] = gv
            elif gf == 3 and gwt == 0:
                rec["angle"] = gv
            elif gf == 4 and gwt == 0:
                rec["area_id"] = gv
        out.append(rec)
    return out


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if not argv:
        print(__doc__)
        return 2
    path = os.path.abspath(argv[0])
    last = 5
    want_cmd = "--cmd" in argv
    for i, a in enumerate(argv):
        if a == "--last" and i + 1 < len(argv):
            last = int(argv[i + 1])
    allrec, n11073 = [], 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("msgId") != 11073:
                continue
            n11073 += 1
            body = bytes.fromhex(r.get("body") or "")
            for rec in parse_11073(body):
                rec["t"] = (r.get("t") or "")[11:23]
                allrec.append(rec)
    print("11073 条数=%d · 含 pos 的上报=%d" % (n11073, sum(1 for x in allrec if x["pos"])))
    if not allrec:
        print("(该轮没有 11073 上报——不能说取不到，只能说这轮没发)")
        return 0
    for rec in allrec[-last:]:
        print("%s map=%s pos=%s area=%s move_status=%s angle=%s" % (
            rec["t"], rec["map_id"], rec["pos"], rec["area_id"], rec["move_status"], rec["angle"]))
    pos = [x for x in allrec if x["pos"] and None not in x["pos"]]
    if pos:
        p = pos[-1]
        print("\n最后一条坐标（可直接回填账号）：")
        print("  pos=%s area_id=%s map_id=%s" % (p["pos"], p["area_id"], p["map_id"]))
        if want_cmd:
            print("  py-run workspace:azupro/raw/azupro/run/accounts.py set 10001 spawn=%d,%d,%d area=%s" % (
                p["pos"][0], p["pos"][1], p["pos"][2], p["area_id"] or 701001))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
