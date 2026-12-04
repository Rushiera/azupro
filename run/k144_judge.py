# -*- coding: utf-8 -*-
"""k144：进场景两判据采样器（只这两件，不看日志段）。

判据 1：`invoke Lens.Gameplay.Login/LoginManager/IsInGameWorld` → invout 的 ret（机器值）
判据 2：MJLog 里 `ITag page=` 行（页面栈；进场景应离开 pagePlatformLogin）

用法：
  python k144_judge.py --log "<MJLog 绝对路径>" --secs 240 --every 15
落盘：run/k144_judge.jsonl（一条采样一行）
"""
import argparse
import json
import os
import re
import time
import urllib.request

RUN_DIR = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(RUN_DIR, "k144_judge.jsonl")
CMD = "http://127.0.0.1:18781/cmd"
RE_ITAG = re.compile(r"\[([0-9:. ]+)\].*ITag page=([A-Za-z0-9_]+), active=(\w)")


def post(obj, timeout=8.0):
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(CMD, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def is_in_game_world():
    """调 IsInGameWorld 并轮询 invout；返回 (ret, raw)。"""
    try:
        post({"cmd": "invoke", "ns": "Lens.Gameplay.Login", "name": "LoginManager",
              "method": "IsInGameWorld", "args": ""})
    except Exception as e:
        return None, "invoke_err:%s" % e
    for _ in range(20):
        time.sleep(0.15)
        try:
            txt = post({"cmd": "invout"})
        except Exception as e:
            return None, "invout_err:%s" % e
        if txt.startswith("{") and "running" in txt:
            continue
        m = re.search(r"ret=(\S+)", txt)
        if m:
            return m.group(1), txt.strip()[:200]
        return None, txt.strip()[:200]
    return None, "invout_timeout"


def itag_lines(path):
    """返回页面栈行（时刻 + page + active），末条在最后。"""
    if not os.path.exists(path):
        return []
    out = []
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for ln in f:
            m = RE_ITAG.search(ln)
            if m:
                out.append({"t": m.group(1), "page": m.group(2), "active": m.group(3)})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", required=True)
    ap.add_argument("--secs", type=int, default=240)
    ap.add_argument("--every", type=int, default=15)
    a = ap.parse_args()
    t0 = time.time()
    n = 0
    while time.time() - t0 < a.secs:
        n += 1
        pages = itag_lines(a.log)
        ret, raw = is_in_game_world()
        rec = {"n": n, "ts": time.strftime("%H:%M:%S"), "elapsed": int(time.time() - t0),
               "IsInGameWorld": ret, "itag_n": len(pages),
               "itag_last": pages[-1] if pages else None,
               "itag_pages": sorted({p["page"] for p in pages}), "raw": raw}
        with open(OUT, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(json.dumps({k: rec[k] for k in ("n", "ts", "IsInGameWorld", "itag_n",
                                             "itag_last", "itag_pages")}, ensure_ascii=False))
        time.sleep(a.every)


if __name__ == "__main__":
    main()
