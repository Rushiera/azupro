# -*- coding: utf-8 -*-
"""批量解包扫描 v4（分片可续、池强制回收、大包跳过）。

用法：py-run k107_scan_batch.py <candidates.json> <out.jsonl> [workers] [maxcount]
- 每次调用只跑 maxcount 个（按 candidates 顺序，跳过 out 里已有）
- 池用 maxtasksperchild=20 + 结束即 terminate（v3 的 join 会挂）
- 文件 > 25 MB 直接记 skip=big（TLS/大美术包，表不可能在里面）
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
MAXN = int(sys.argv[4]) if len(sys.argv) > 4 else 400
MAXBYTES = 25 * 1024 * 1024
RUN = os.path.join(os.path.dirname(OUT), "wlog4", str(int(time.time())))


def scan_one(name):
    import gc
    import UnityPy
    import UnityPy.helpers.ArchiveStorageManager as ASM

    ASM.UNITY3D_SIGNATURE = SIG
    UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
    UnityPy.set_assetbundle_decrypt_key(KEY)
    p = os.path.join(D, name)
    rec = {"bundle": name}
    env = None
    try:
        rec["file"] = os.path.getsize(p)
        if rec["file"] > MAXBYTES:
            rec["skip"] = "big"
            return rec
        env = UnityPy.load(p)
        types, ab, texts, mbs = {}, "", [], []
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
                    mbs.append(o.read().m_Name)
                except Exception:
                    mbs.append("?")
        rec.update({"ab": ab, "types": types, "texts": texts[:40], "ntext": len(texts), "mb": mbs[:40]})
        low = ab.lower()
        rec["flag"] = ("table" in low) or ("mmap" in low) or ("lang" in low) or (len(texts) >= 3) or (len(mbs) >= 3)
    except Exception as e:
        rec["err"] = "%s: %s" % (type(e).__name__, str(e)[:150])
    del env
    gc.collect()
    return rec


def worker(job):
    name, rundir = job
    p = os.path.join(rundir, "w-%d.jsonl" % os.getpid())
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps({"phase": "start", "bundle": name}) + "\n")
        f.flush()
        rec = scan_one(name)
        f.write(json.dumps({"phase": "done", "rec": rec}, ensure_ascii=False) + "\n")
        f.flush()


def main():
    os.makedirs(RUN, exist_ok=True)
    with open(CAND, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data.get("bundles") or []
    names = [x.get("bundle") if isinstance(x, dict) else str(x) for x in data]

    done = set()
    if os.path.exists(OUT):
        with open(OUT, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    done.add(json.loads(line)["bundle"])
                except Exception:
                    pass
    todo = [n for n in names if n not in done][:MAXN]
    print("names=%d done=%d todo=%d workers=%d" % (len(names), len(done), len(todo), WORKERS), flush=True)
    if not todo:
        print("NOTHING TODO")
        return

    t0 = time.time()
    pool = mp.Pool(WORKERS, maxtasksperchild=20)
    try:
        for _ in pool.imap_unordered(worker, [(n, RUN) for n in todo], chunksize=1):
            pass
    except Exception as e:
        print("POOL-ERR %s: %s" % (type(e).__name__, str(e)[:120]), flush=True)
    finally:
        pool.terminate()
        pool.join()

    res, lost = {}, {}
    for p in glob.glob(os.path.join(RUN, "w-*.jsonl")):
        with open(p, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if o.get("phase") == "start":
                    lost[o["bundle"]] = 1
                elif o.get("phase") == "done":
                    res[o["rec"]["bundle"]] = o["rec"]
                    lost.pop(o["rec"]["bundle"], None)

    with open(OUT, "a", encoding="utf-8") as f:
        for b, rec in res.items():
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        for b in lost:
            f.write(json.dumps({"bundle": b, "err": "worker_crash"}, ensure_ascii=False) + "\n")

    hits = [r for r in res.values() if r.get("flag")]
    print("scanned=%d crashed=%d flags=%d  %.1fs" % (len(res), len(lost), len(hits), time.time() - t0), flush=True)
    for r in hits:
        print("  HIT %s ab=%s ntext=%s" % (r["bundle"], (r.get("ab") or "")[:120], r.get("ntext")), flush=True)
    if lost:
        print("  LOST:", list(lost)[:6], flush=True)


if __name__ == "__main__":
    main()
