# -*- coding: utf-8 -*-
"""批量解包扫描：读每个 .r 的 AssetBundle 逻辑名 + 对象类型 + TextAsset 名。

用途（todo #92）：在 9,263 个 .r 里定位承载 TD*Table 的包。
判据：AssetBundle.m_Name 含 `table`/`config` → 候选；TextAsset.m_Name 含已知表名（hero/pet/td_*）。

用法：
  py-run k103_bulk_scan.py <candidates.json> <out.jsonl> [workers] [limit]
  candidates.json: [{bundle: "xxx.r", ...}, ...]（k102 产物）或 {"bundles":[...]}（原索引）
可续跑：out.jsonl 里已出现的 bundle 会跳过。
"""
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

D = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets\.res\default_package"
KEY = b"z4l23bh5#35h&321"
SIG = b"#$manjuuunity*!@"

CAND = sys.argv[1]
OUT = sys.argv[2]
WORKERS = int(sys.argv[3]) if len(sys.argv) > 3 else 8
LIMIT = int(sys.argv[4]) if len(sys.argv) > 4 else 0


def load_names():
    with open(CAND, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data.get("bundles") or []
    names = []
    for x in data:
        names.append(x.get("bundle") if isinstance(x, dict) else str(x))
    return names


def scan_one(name):
    import UnityPy
    import UnityPy.helpers.ArchiveStorageManager as ASM

    ASM.UNITY3D_SIGNATURE = SIG
    UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"
    UnityPy.set_assetbundle_decrypt_key(KEY)
    p = os.path.join(D, name)
    rec = {"bundle": name, "file": 0}
    try:
        rec["file"] = os.path.getsize(p)
        env = UnityPy.load(p)
        types = {}
        ab = ""
        texts = []
        mb = []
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
    return rec


def main():
    names = load_names()
    done = set()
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
    if not todo:
        return
    t0 = time.time()
    hits = 0
    with open(OUT, "a", encoding="utf-8") as f, ProcessPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(scan_one, n): n for n in todo}
        for i, fu in enumerate(as_completed(futs), 1):
            rec = fu.result()
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if rec.get("flag"):
                hits += 1
                print("  HIT %s ab=%r ntext=%s types=%s" % (
                    rec["bundle"], (rec.get("ab") or "")[:110], rec.get("ntext"), rec.get("types")), flush=True)
            if i % 200 == 0:
                f.flush()
                print("  ...%d/%d  %.1fs  hits=%d" % (i, len(todo), time.time() - t0, hits), flush=True)
    print("done %d in %.1fs hits=%d -> %s" % (len(todo), time.time() - t0, hits, OUT), flush=True)


if __name__ == "__main__":
    main()
