# -*- coding: utf-8 -*-
"""k70_pd：5001 到达后**即时**读 `SCEnterGame` 实例的四个闸字段（L1 收窄后的 L3 目标）。

为什么需要：L1（`2026-12-03_dealgameenter-result/`）把「进场景」的剩余未知收窄成三个值——
`reconnect` = `*(u8)(msg+41)` · 三 bool = `*(u8)(msg+44/+52/+60)`（另有 `data` = `*(qword)(msg+32)`，
只参与 L107 的 `(reconnect==0 || data!=null)`）。要读它们需要 **msg 实例指针**；agent 没有
「方法入口 hook」，但 `scanmem` 能按 klass 扫托管堆——只要在 5001 被处理后的几秒内扫。

判据（三态，跑之前先写死）：
  A 命中且可读   → 输出 `{}` 四字段值 + klass/addr；判据 = 对象头 8B == klass 且次 8B == 0
  B 扫到 0 命中  → 记 `no_hit`（可能是 GC 已回收 / 5001 未到 / klass 取错），不写「值 = 0」
  C agent/gate 不可用 → 记 `blocked` + 原因

用法
  py-run workspace:azupro/raw/azupro/run/k70_pd.py --gate-log D:/Mau/WorkSpace/azupro/raw/azupro/run/gate_k70d.jsonl
前置：gate 已在 32001 跑、游戏已到 `pagePlatformLogin`、agent 18781 活。
"""
import json
import os
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"
RUN = os.path.dirname(os.path.abspath(__file__))
OUT = None
T0 = time.time()
GATE_LOG = os.path.join(RUN, "gate_k70d.jsonl")
NS = "Protocal.Cs"
CLS = "SCEnterGame"


def rec(ev, **kw):
    o = {"ev": ev, "t": round(time.time() - T0, 3), "wall": time.strftime("%H:%M:%S")}
    o.update(kw)
    OUT.write(json.dumps(o, ensure_ascii=False) + "\n")
    OUT.flush()


def post(obj, timeout=30.0):
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(AGENT + "/cmd", data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode("utf-8", "replace")
    try:
        return json.loads(body)
    except Exception:
        return {"ok": False, "raw": body[:300]}


def get_root(timeout=2.0):
    with urllib.request.urlopen(AGENT + "/", timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def peek(addr, n):
    try:
        return post({"cmd": "peek", "addr": hex(addr), "len": str(n)}, timeout=10.0).get("hex", "")
    except Exception:
        return ""


def u64(hexs):
    try:
        b = bytes.fromhex(hexs)
        return int.from_bytes(b[:8], "little") if len(b) >= 8 else None
    except Exception:
        return None


def u8(hexs):
    try:
        b = bytes.fromhex(hexs)
        return b[0] if b else None
    except Exception:
        return None


def gate_has_tcp_ack(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if '"ev": "tcp_ack_sent"' in line:
                    return True
    except Exception:
        pass
    return False


def find_klass(keyword, want):
    try:
        items = post({"cmd": "scan", "keyword": keyword, "limit": 40}, timeout=60.0).get("items", [])
    except Exception as e:
        rec("fail", why="scan_error", err=str(e))
        return None, []
    hit = None
    for it in items:
        cls = it.get("cls") or it.get("name")
        if cls == want:
            hit = int(it["ptr"], 16)
    return hit, items


def main(argv):
    global OUT, GATE_LOG
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    for i, a in enumerate(argv):
        if a == "--gate-log" and i + 1 < len(argv):
            GATE_LOG = os.path.abspath(argv[i + 1])
    tag = time.strftime("k70pd_%H%M%S")
    OUT = open(os.path.join(RUN, tag + ".jsonl"), "w", encoding="utf-8")
    rec("start", gate_log=GATE_LOG)

    try:
        info = get_root(2.0)
        rec("agent_up", pid=info.get("pid"), ga=info.get("game_assembly"))
    except Exception as e:
        rec("fail", why="agent_not_up", err=str(e))
        return 3

    klass, items = find_klass(CLS, "%s.%s" % (NS, CLS))
    rec("klass_scan", keyword=CLS, count=len(items), klass=hex(klass) if klass else None,
        names=[(it.get("cls") or it.get("name")) for it in items[:12]])
    if not klass:
        rec("fail", why="klass_missing", hint="scan 未命中 Protocal.Cs.SCEnterGame")
        return 4

    # 「Check」类的完整条目（找 ns —— L3 的另一个目标）
    _, chk = find_klass("Check", "")
    rec("check_scan", items=[{"cls": it.get("cls"), "ns": it.get("ns"), "ptr": it.get("ptr")}
                             for it in chk[:12]])

    # 触发登录链（invoke SdkLoginin）
    try:
        post({"cmd": "invoke", "ns": "Lens.Gameplay.Login", "name": "LoginManager",
              "method": "SdkLoginin", "args": "", "obj": ""}, timeout=15.0)
    except Exception as e:
        rec("fail", why="invoke_error", err=str(e))
        return 5
    t_inv = time.time()
    rec("invoked", method="SdkLoginin")

    # 等 gate 真发出四帧（tcp_ack_sent）
    dl = time.time() + 40
    got = False
    while time.time() < dl:
        if gate_has_tcp_ack(GATE_LOG):
            got = True
            break
        time.sleep(0.25)
    rec("gate_ack", seen=got, dt=round(time.time() - t_inv, 2))

    # 5001 被处理 → 实例在堆上；连扫 3 次（GC 可能很快回收）
    want = klass
    for rnd in range(3):
        time.sleep(1.0)
        try:
            sm = post({"cmd": "scanmem", "klass": hex(want), "limit": 64, "maxmb": 3072}, timeout=40.0)
        except Exception as e:
            rec("scanmem", round=rnd, err=str(e))
            continue
        hits = sm.get("hits") or []
        rec("scanmem", round=rnd, count=sm.get("count"), shown=len(hits))
        good = []
        for h in hits[:48]:
            a = int(h, 16)
            head = peek(a, 16)
            if u64(head[0:16]) != want:
                continue
            mon = u64(head[16:32]) if len(head) >= 32 else None
            if mon != 0:
                continue
            good.append(a)
        rec("filtered", round=rnd, n=len(good), addrs=[hex(x) for x in good[:6]])
        if not good:
            continue
        for a in good[:4]:
            reconnect = u8(peek(a + 0x29, 1))
            b44 = u8(peek(a + 0x2C, 1))
            b52 = u8(peek(a + 0x34, 1))
            b60 = u8(peek(a + 0x3C, 1))
            data = u64(peek(a + 0x20, 8))
            rec("fields", addr=hex(a), reconnect=reconnect,
                b44=b44, b52=b52, b60=b60, data=hex(data) if data else None,
                judge="reconnect!=0 || Check(102)==0 → InitGame")
        break

    rec("done")
    OUT.close()
    print("done → %s" % OUT.name)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
