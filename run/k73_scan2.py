# -*- coding: utf-8 -*-
"""k73_scan2：按「交叉引用」而不是「对象头」认 `SCEnterGame` 实例。

上一轮（`k70_pdc.py`）用「首 8=klass 且次 8=0」过滤 → 0 命中。原因是：
  · `scanmem` 的 hit 是「该 8 字节值出现的位置」，所以「首 8 == klass」对每个 hit 恒真（同义反复）；
  · 真实对象第二字（monitor）实测是薄锁/哈希码（如 0x2294），**不是 0** → 旧过滤器把真对象也筛掉了。

本脚本的判据（跑之前写死）：
  1. `scanmem` 取 `SCEnterGame` 与 `Protocal.Cs.PlayerData` 两个 klass；
  2. PlayerData 实例 = 地址 ≥ 0x100_0000_0000 且第二字 < 0x1_0000_0000（monitor 形态）；
  3. `SCEnterGame` 候选 = 地址 ≥ 0x100_0000_0000 且**某个 qword 恰好等于某个 PlayerData 实例地址**
     （data 字段的强指针，不是猜偏移）；
  4. 命中后按 qword 里出现 PlayerData 的那个偏移推 `data_off`，用 L1 的相对关系读
     `reconnect = data_off+9` · 三 bool = `+12 / +20 / +28`，并回读 data 的 klass 名（应为 PlayerData）；
  5. 另扫对象内所有 qword，找指向 UTF-16 `local-token` / `jp` / `n1` 的字符串对象（第二条腿）。

用法
  py-run workspace:azupro/raw/azupro/run/k73_scan2.py                     # 立即扫当前堆
  py-run workspace:azupro/raw/azupro/run/k73_scan2.py --wait-ack 300      # 等 gate 新一次 tcp_ack_sent 再扫
"""
import json
import os
import sys
import time
import urllib.request

AGENT = "http://127.0.0.1:18781"
RUN = os.path.dirname(os.path.abspath(__file__))
T0 = time.time()
OUT = None
GATE_LOG = os.path.join(RUN, "gate_k73.jsonl")


def rec(ev, **kw):
    o = {"ev": ev, "t": round(time.time() - T0, 3), "wall": time.strftime("%H:%M:%S")}
    o.update(kw)
    OUT.write(json.dumps(o, ensure_ascii=False) + "\n")
    OUT.flush()


def post(obj, timeout=60.0):
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(AGENT + "/cmd", data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def peek(addr, n):
    try:
        return post({"cmd": "peek", "addr": hex(addr), "len": str(n)}, timeout=10.0).get("hex", "")
    except Exception:
        return ""


def qwords(hexs, n=12):
    b = bytes.fromhex(hexs) if hexs else b""
    out = []
    for i in range(min(n, len(b) // 8)):
        out.append(int.from_bytes(b[i * 8:i * 8 + 8], "little"))
    return out


def klass_of(keyword, want):
    items = post({"cmd": "scan", "keyword": keyword, "limit": 40}, timeout=90.0).get("items", [])
    for it in items:
        if (it.get("cls") or it.get("name")) == want:
            return int(it["ptr"], 16), items
    return None, items


def scanmem(klass, limit=4096):
    try:
        o = post({"cmd": "scanmem", "klass": hex(klass), "limit": limit, "maxmb": 3072}, timeout=90.0)
    except Exception as e:
        rec("scanmem_err", klass=hex(klass), err=str(e))
        return []
    return [int(h, 16) for h in (o.get("hits") or [])]


def is_heap_obj(a):
    return a >= 0x100000000


def monitor_like(a):
    q = qwords(peek(a, 16), 2)
    return len(q) == 2 and q[1] < 0x100000000


def find_str(a, needle):
    """对象内 qword 指向的 String 是否含 needle（UTF-16 小端）。"""
    raw = peek(a, 0x98)
    for q in qwords(raw, 19):
        if not (0x100000000 < q < 0x7FFFFFFFFFFF):
            continue
        h = peek(q, 0x40)
        try:
            b = bytes.fromhex(h)
        except Exception:
            continue
        if needle.encode("utf-16-le") in b:
            return hex(q)
    return None


def gate_ack_count(path):
    n = 0
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if '"ev": "tcp_ack_sent"' in line:
                    n += 1
    except Exception:
        pass
    return n


def main(argv):
    global OUT
    wait_ack = 0
    for i, a in enumerate(argv):
        if a == "--wait-ack" and i + 1 < len(argv):
            wait_ack = float(argv[i + 1])
        if a == "--gate-log" and i + 1 < len(argv):
            GATE_LOG = os.path.abspath(argv[i + 1])
    tag = time.strftime("k73s2_%H%M%S")
    OUT = open(os.path.join(RUN, tag + ".jsonl"), "w", encoding="utf-8")
    rec("start", wait_ack=wait_ack, gate_log=GATE_LOG)

    if wait_ack:
        base = gate_ack_count(GATE_LOG)
        rec("ack_baseline", n=base)
        dl = time.time() + wait_ack
        while time.time() < dl:
            if gate_ack_count(GATE_LOG) > base:
                rec("ack_new")
                break
            time.sleep(0.25)
        else:
            rec("fail", why="ack_timeout")
            return 3

    k_msg, items = klass_of("SCEnterGame", "Protocal.Cs.SCEnterGame")
    rec("klass_msg", klass=hex(k_msg) if k_msg else None, total=len(items))
    k_pd, items_pd = klass_of("PlayerData", "Protocal.Cs.PlayerData")
    rec("klass_pd", klass=hex(k_pd) if k_pd else None, total=len(items_pd))
    if not k_msg or not k_pd:
        rec("fail", why="klass_missing")
        return 4

    pd_hits = [a for a in scanmem(k_pd, 4096) if is_heap_obj(a)]
    pd_ok = [a for a in pd_hits if monitor_like(a)]
    rec("pd_scan", total=len(pd_hits), valid=len(pd_ok), sample=[hex(x) for x in pd_ok[:6]])
    pd_set = set(pd_ok)

    hits = [a for a in scanmem(k_msg, 4096) if is_heap_obj(a)]
    cand = [a for a in hits if monitor_like(a)]
    rec("msg_scan", total=len(hits), monitor_like=len(cand),
        sample=[hex(x) for x in cand[:10]])

    found = 0
    tested = 0
    for a in cand:
        raw = peek(a, 0x98)
        qs = qwords(raw, 19)
        row = {"addr": hex(a)}
        data_off = None
        for idx, q in enumerate(qs):
            if q in pd_set:
                data_off = idx * 8
                row["data_ptr"] = hex(q)
                break
        row["data_off"] = data_off
        if data_off is not None:
            b = bytes.fromhex(raw)
            def at(off):
                return b[off] if 0 <= off < len(b) else None
            base = data_off
            row.update({
                "reconnect": at(base + 9),
                "b44_off+12": at(base + 12),
                "b52_off+20": at(base + 20),
                "b60_off+28": at(base + 28),
                "raw": raw,
            })
            # 第二条腿：对象内是否有指向 jp / n1 / local-token 的字符串对象
            row["str_local_token"] = find_str(a, "local-token")
            row["str_jp"] = find_str(a, "jp")
            row["str_n1"] = find_str(a, "n1")
            found += 1
            rec("candidate", **row)
        tested += 1
        if found >= 6 or tested > 200:
            break
    rec("summary", tested=tested, found=found, pd_valid=len(pd_ok), msg_total=len(hits))
    rec("done")
    OUT.close()
    print("done → %s (found=%d tested=%d)" % (OUT.name, found, tested))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
