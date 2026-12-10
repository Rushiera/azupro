"""Bulk name scan: 解每个 .r 的目录，取内部 asset 名（含 AssetBundle.m_Name），匹配 needle 清单。

为什么必须解包：本作 bundle 用 #$manjuuunity*!@ 变体 UnityCN 加密，**目录段加密**
⇒ 原始字节里搜不到任何资源名（实测 visible=False），字节搜结构性无效。

用法:
  py gapscan_names_bulk.py <dir> <needles.txt> <out.jsonl> [workers] [limit]

输出 jsonl 每行: {file,size,ab,matched:[names],err}
可续跑：out.jsonl 已有的 file 跳过。
"""
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

DIR = sys.argv[1]
NEEDLES = sys.argv[2]
OUT = sys.argv[3]
WORKERS = int(sys.argv[4]) if len(sys.argv) > 4 and sys.argv[4].isdigit() else 6
LIMIT = int(sys.argv[5]) if len(sys.argv) > 5 and sys.argv[5].isdigit() else 0

KEY = b"z4l23bh5#35h&321"
SIG = b"#$manjuuunity*!@"

NEEDLES_LIST = []


def load_needles():
    ns = []
    for line in open(NEEDLES, encoding="utf-8"):
        s = line.strip()
        if s and not s.startswith("#"):
            ns.append(s)
    return ns


def init():
    global NEEDLES_LIST
    import UnityPy
    import UnityPy.helpers.ArchiveStorageManager as ASM

    ASM.UNITY3D_SIGNATURE = SIG
    UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
    UnityPy.set_assetbundle_decrypt_key(KEY)
    NEEDLES_LIST = load_needles()


def scan_one(path):
    import UnityPy

    rec = {"file": os.path.basename(path), "size": 0, "ab": "", "matched": [], "names": 0}
    try:
        rec["size"] = os.path.getsize(path)
        env = UnityPy.load(path)
        # 只读 AssetBundle 对象的 m_Name：YooAsset 命名 = `d_assets_<资源路径>`，
        # 资源名已在其中；解其它 object 会解压纹理/网格数据，慢一个数量级。
        for o in env.objects:
            if o.type.name != "AssetBundle":
                continue
            try:
                ab = str(o.read().m_Name)
            except Exception:
                break
            rec["ab"] = ab
            rec["names"] = 1
            low = ab.lower()
            for nd in NEEDLES_LIST:
                if nd.lower() in low:
                    rec["matched"].append(nd)
            break
    except Exception as e:
        rec["err"] = "%s: %s" % (type(e).__name__, str(e)[:120])
    return rec


def main():
    files = [os.path.join(DIR, f) for f in os.listdir(DIR) if os.path.isfile(os.path.join(DIR, f))]
    files.sort()
    done = set()
    if os.path.exists(OUT):
        for line in open(OUT, encoding="utf-8"):
            try:
                done.add(json.loads(line)["file"])
            except Exception:
                pass
    todo = [f for f in files if os.path.basename(f) not in done]
    if LIMIT:
        todo = todo[:LIMIT]
    t0 = time.time()
    n = 0
    hits = 0
    errs = 0
    with open(OUT, "a", encoding="utf-8", newline="\n") as fo, \
            ProcessPoolExecutor(max_workers=WORKERS, initializer=init) as ex:
        futs = {ex.submit(scan_one, p): p for p in todo}
        for fu in as_completed(futs):
            n += 1
            try:
                rec = fu.result()
            except Exception as e:
                errs += 1
                continue
            if rec.get("err"):
                errs += 1
            if rec.get("matched"):
                hits += 1
            fo.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if n % 50 == 0:
                fo.flush()
                sys.stderr.write("progress %d/%d hits=%d errs=%d %.0fs\n" % (n, len(todo), hits, errs, time.time() - t0))
                sys.stderr.flush()
    print("DONE files=%d todo=%d hits=%d errs=%d elapsed=%.0fs out=%s"
          % (len(files), len(todo), hits, errs, time.time() - t0, OUT))


if __name__ == "__main__":
    main()
