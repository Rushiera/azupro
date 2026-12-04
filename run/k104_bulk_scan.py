# -*- coding: utf-8 -*-
"""批量解包扫描 v2（崩溃可分、可续跑）。

v1 问题：10 worker 时某包把子进程打死 → BrokenProcessPool 整批失败、无法定位。
v2 做法：
  - 每 worker 写自己的 append 日志：先写 {"phase":"start","bundle":X}，再写 {"phase":"done",...}
  - 父进程每完成一条即并入主 out.jsonl（去重）
  - 池崩 → 扫描各 worker 日志找「只有 start 没有 done」的包 → 记 err=worker_crash 并跳过 → 重启池
用法：py-run k104_bulk_scan.py <candidates.json> <out.jsonl> [workers] [limit]
"""
import glob
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

D = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\default_package"
KEY = b"z4l23bh5#35h&321"
SIG = b"#$manjuuunity*!@"

CAND, OUT = sys.argv[1], sys.argv[2]
WORKERS = int(sys.argv[3]) if len(sys.argv) > 3 else 6
LIMIT = int(sys.argv[4]) if len(sys.argv) > 4 else 0
WDIR = os.path.join(os.path.dirname(OUT), "wlog")


def wpath(i):
    return os.path.join(WDIR, "w%d.jsonl" % i)


def scan_chunk(jobs):
    """worker：逐个扫，写自己的日志。jobs = [(idx, bundle)]"""
    import UnityPy
    import UnityPy.helpers.ArchiveStorageManager as ASM

    ASM.UNITY3D_SIGNATURE = SIG
    UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
    UnityPy.set_assetbundle_decrypt_key(KEY)
    idx = jobs[0][0]
    fh = open(wpath(idx), "a", encoding="utf-8")
    for _, name in jobs:
        fh.write(json.dumps({"phase": "start", "bundle": name}) + "\n")
        fh.flush()
        rec = {"bundle": name}
        p = os.path.join(D, name)
        try:
            rec["file"] = os.path.getsize(p)
            env = UnityPy.load(p)
            types, ab, texts, mb = {}, "", [], []
            for o in env.objects:
                t = o.type.name
                types[t] = types.get(t, 0) + 1
                if t == "AssetBundle" and not ab:
                    try:
                        ab = o.read().m_Name
                    except Exception:
                        pass
                elif t == "TextAsset":
                    try:
                        d = o.read()
                        texts.append({"name": d.m_Name, "len": len(d.m_Script)})
                    except Exception:
                        texts.append({"name": "?", "len": -1})
                elif t == "MonoBehaviour":
                    try:
                        mb.append(o.read().m_Name)
                    except Exception:
                        mb.append("?")
            rec.update({"ab": ab, "types": types, "texts": texts[:80], "ntext": len(texts), "mb": mb[:40]})
            low = ab.lower()
            rec["flag"] = ("table" in low) or ("config" in low) or ("lang" in low) or (len(texts) >= 3)
        except Exception as e:
            rec["err"] = "%s: %s" % (type(e).__name__, str(e)[:150])
        fh.write(json.dumps({"phase": "done", "rec": rec}, ensure_ascii=False) + "\n")
        fh.flush()
    fh.close()


def load_names():
    with open(CAND, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data.get("bundles") or []
    return [x.get("bundle") if isinstance(x, dict) else str(x) for x in data]


def main():
    os.makedirs(WDIR, exist_ok=True)
    names = load_names()
    done, crashed = set(), set()
    if os.path.exists(OUT):
        with open(OUT, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    done.add(json.loads(line)["bundle"])
                except Exception:
                    pass
    todo = [n for n in names if n not in done]
    if LIMIT:
        todo = todo[:LIMIT]
    print("total=%d done=%d todo=%d workers=%d" % (len(names), len(done), len(todo), WORKERS), flush=True)
    t0 = time.time()
    n_done = 0
    while todo:
        batch, todo = todo[:1200], todo[1200:] if len(todo) > 1200 else []
        if not batch:
            batch, todo = todo, []
        # 按 worker 编号切块
        chunks = [[] for _ in range(WORKERS)]
        for i, n in enumerate(batch):
            chunks[i % WORKERS].append((i % WORKERS, n))
        for c in glob.glob(os.path.join(WDIR, "w*.jsonl")):
            os.remove(c)
        try:
            with ProcessPoolExecutor(max_workers=WORKERS) as ex:
                futs = [ex.submit(scan_chunk, c) for c in chunks if c]
                for fu in as_completed(futs):
                    fu.result()
        except Exception as e:
            print("  POOL-BROKEN %s: %s" % (type(e).__name__, str(e)[:100]), flush=True)
        # 汇总 worker 日志
        started = {}
        results = []
        for p in sorted(glob.glob(os.path.join(WDIR, "w*.jsonl"))):
            with open(p, "r", encoding="utf-8") as f:
                for line in f:
                    try:
                        o = json.loads(line)
                    except Exception:
                        continue
                    if o.get("phase") == "start":
                        started[o["bundle"]] = started.get(o["bundle"], 0) + 1
                    elif o.get("phase") == "done":
                        results.append(o["rec"])
                        started.pop(o["rec"]["bundle"], None)
        # 未回 done 的 = 崩溃点
        lost = list(started.keys())
        with open(OUT, "a", encoding="utf-8") as f:
            for rec in results:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                n_done += 1
                if rec.get("flag"):
                    print("  HIT %s ab=%r ntext=%s types=%s" % (
                        rec["bundle"], (rec.get("ab") or "")[:110], rec.get("ntext"), rec.get("types")), flush=True)
            for b in lost:
                f.write(json.dumps({"bundle": b, "err": "worker_crash"}, ensure_ascii=False) + "\n")
                crashed.add(b)
        if lost:
            print("  LOST %d (worker crash): %s" % (len(lost), lost[:5]), flush=True)
        print("  batch done: %d results / %d lost, %.1fs" % (len(results), len(lost), time.time() - t0), flush=True)
    print("ALL DONE results=%d crashed=%d in %.1fs -> %s" % (n_done, len(crashed), time.time() - t0, OUT), flush=True)


if __name__ == "__main__":
    main()
