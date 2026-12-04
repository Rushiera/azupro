# -*- coding: utf-8 -*-
"""批量解包扫描 v3：multiprocessing.Pool + maxtasksperchild（回收内存）+ 每任务落盘。

为什么 v2 会死：ProcessPoolExecutor 的 worker 长跑、内存累积 → 进程被杀 → 整批 BrokenProcessPool。
v3：
  - Pool(maxtasksperchild=20)：每 20 个任务换一个新进程，内存不累积
  - worker 自己把结果 append 到 wdir/w-<pid>.jsonl（含 start 标记）→ 崩溃点可定位
  - 父进程按批（300）跑，跑完汇总日志到主 out.jsonl 并去重；同一条连续崩 2 次记 worker_crash 跳过
用法：py-run k105_bulk_scan.py <candidates.json> <out.jsonl> [workers] [limit]
"""
import glob
import json
import multiprocessing as mp
import os
import sys
import time

D = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\default_package"
KEY = b"z4l23bh5#35h&321"
SIG = b"#$manjuuunity*!@"

CAND, OUT = sys.argv[1], sys.argv[2]
WORKERS = int(sys.argv[3]) if len(sys.argv) > 3 else 6
LIMIT = int(sys.argv[4]) if len(sys.argv) > 4 else 0
WDIR = os.path.join(os.path.dirname(OUT), "wlog3")


def scan_one(name):
    import gc
    import UnityPy
    import UnityPy.helpers.ArchiveStorageManager as ASM

    ASM.UNITY3D_SIGNATURE = SIG
    UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
    UnityPy.set_assetbundle_decrypt_key(KEY)
    rec = {"bundle": name}
    p = os.path.join(D, name)
    env = None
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
    del env
    gc.collect()
    return rec


def worker(name):
    """每任务：先写 start 再写 done（崩溃可定位）"""
    p = os.path.join(WDIR, "w-%d.jsonl" % os.getpid())
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps({"phase": "start", "bundle": name}) + "\n")
        f.flush()
        rec = scan_one(name)
        f.write(json.dumps({"phase": "done", "rec": rec}, ensure_ascii=False) + "\n")
        f.flush()


def load_names():
    with open(CAND, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data.get("bundles") or []
    return [x.get("bundle") if isinstance(x, dict) else str(x) for x in data]


def collect():
    res, started = {}, {}
    for p in glob.glob(os.path.join(WDIR, "w-*.jsonl")):
        with open(p, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if o.get("phase") == "start":
                    started[o["bundle"]] = started.get(o["bundle"], 0) + 1
                elif o.get("phase") == "done":
                    res[o["rec"]["bundle"]] = o["rec"]
                    started.pop(o["rec"]["bundle"], None)
    return res, started


def main():
    os.makedirs(WDIR, exist_ok=True)
    names = load_names()
    done = set()
    if os.path.exists(OUT):
        with open(OUT, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    o = json.loads(line)
                    if o.get("err") != "worker_crash":
                        done.add(o["bundle"])
                except Exception:
                    pass
    todo = [n for n in names if n not in done]
    if LIMIT:
        todo = todo[:LIMIT]
    print("total=%d done=%d todo=%d workers=%d" % (len(names), len(done), len(todo), WORKERS), flush=True)
    t0, crash_cnt, n_ok = time.time(), {}, 0
    while todo:
        batch = todo[:300]
        todo = todo[300:]
        for c in glob.glob(os.path.join(WDIR, "w-*.jsonl")):
            os.remove(c)
        try:
            with mp.Pool(WORKERS, maxtasksperchild=20) as pool:
                for _ in pool.imap_unordered(worker, batch, chunksize=1):
                    pass
        except Exception as e:
            print("  POOL-ERR %s: %s" % (type(e).__name__, str(e)[:120]), flush=True)
        res, started = collect()
        with open(OUT, "a", encoding="utf-8") as f:
            for b, rec in res.items():
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                n_ok += 1
                if rec.get("flag"):
                    print("  HIT %s ab=%r ntext=%s types=%s" % (
                        b, (rec.get("ab") or "")[:110], rec.get("ntext"), rec.get("types")), flush=True)
            for b, c in started.items():
                crash_cnt[b] = crash_cnt.get(b, 0) + c
                if crash_cnt[b] >= 2:
                    f.write(json.dumps({"bundle": b, "err": "worker_crash"}, ensure_ascii=False) + "\n")
                    print("  SKIP %s (crashed x%d)" % (b, crash_cnt[b]), flush=True)
                else:
                    todo.append(b)
        print("  batch: ok=%d missed=%d left=%d  %.1fs" % (len(res), len(started), len(todo), time.time() - t0), flush=True)
    print("ALL DONE ok=%d in %.1fs -> %s" % (n_ok, time.time() - t0, OUT), flush=True)


if __name__ == "__main__":
    main()
