"""QueryBool 语义测绘（只读）。

用途：对多个 ConstType 值分别 invoke `TDGameTable.QueryBool(id, default)`，记录返回值。
判据：
  - 若 QueryBool(id, 1) == 1 且 QueryBool(id, 0) == 0 → 该 id 查不到行，返回的是「默认值」参数（分支：row==null → return default）。
  - 若两个默认值下返回同一值 → 该 id 有行，返回的是表数据真值。

用法：py-run workspace:azupro/raw/azupro/run/qb_probe.py [id1,id2,...]
"""

import json
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:18781/cmd"


def post(payload, timeout=10.0):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        BASE, data=data, headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def invoke(args, method="QueryBool", ns="Azur.Gameplay.Table", name="TDGameTable", obj=""):
    payload = {"cmd": "invoke", "ns": ns, "name": name, "method": method, "args": args}
    if obj:
        payload["obj"] = obj
    prev = post({"cmd": "invout"}).strip()          # 先记下旧槽值：否则新调用未落槽时读到上一条（实测会整体错位一位）
    post(payload)
    for _ in range(60):
        out = post({"cmd": "invout"}).strip()
        if out != prev and out.startswith(("OK ", "ERR")):
            return out
        time.sleep(0.02)
    return "TIMEOUT|" + out[:120]


def parse_ret(line):
    for tok in line.split():
        if tok.startswith("ret="):
            return tok[4:]
        if tok.startswith("exc=") and tok != "exc=0x0":
            return "EXC:" + tok[4:]
    return "?"


def main():
    ids = sys.argv[1] if len(sys.argv) > 1 else "102,0,1,2,9999"
    rows = []
    for cid in [int(x) for x in ids.split(",") if x.strip()]:
        r1 = invoke(f"{cid}|1")
        r0 = invoke(f"{cid}|0")
        rows.append({"id": cid, "d1": parse_ret(r1), "d0": parse_ret(r0), "raw1": r1, "raw0": r0})
        print(f"id={cid:<6} QueryBool(id,1)={parse_ret(r1):<14} QueryBool(id,0)={parse_ret(r0)}")
    with open(r"D:\Mau\WorkSpace\azupro\raw\azupro\run\qb_probe.jsonl", "a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
