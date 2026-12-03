# -*- coding: utf-8 -*-
"""国服 StreamingAssets 相同资源 -> 日服文件的硬链接（可续跑，逐条日志）
用法: py-run ... --limit=100 / --limit=0 全量
"""
import os, sys, json, shutil

A = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets"
B = r"D:\SteamLibrary\Game\YostarGames\AzurPromilia\AzurPromilia_Game\AzurPromilia_Data\StreamingAssets"
SAME = r"D:\Mau\WorkSpace\tools\CatTemp\azupro_same_hash.jsonl"
CROSS = r"D:\Mau\WorkSpace\tools\CatTemp\azupro_cross_full.json"
LOG = r"D:\Mau\WorkSpace\tools\CatTemp\azupro_link_log.jsonl"

limit = 0
for a in sys.argv[1:]:
    if a.startswith("--limit="):
        limit = int(a.split("=", 1)[1])

plan = []
with open(SAME, encoding="utf-8") as f:
    for ln in f:
        d = json.loads(ln)
        if d["same"]:
            plan.append((d["rel"], d["rel"], d["size"]))
with open(CROSS, encoding="utf-8") as f:
    for c in json.load(f):
        plan.append((c["b"], c["a_list"][0][0], c["sizeB"]))

done = set()
if os.path.exists(LOG):
    with open(LOG, encoding="utf-8") as f:
        for ln in f:
            try:
                d = json.loads(ln)
                if d["result"] == "ok":
                    done.add(d["b"])
            except Exception:
                pass

todo = [p for p in plan if p[0] not in done]
if limit:
    todo = todo[:limit]

stats = {"ok": 0, "skip_same_inode": 0, "err": 0, "freed": 0}
errs = []
with open(LOG, "a", encoding="utf-8") as log:
    for relB, relA, size in todo:
        pb = os.path.join(B, relB.replace("/", "\\"))
        pa = os.path.join(A, relA.replace("/", "\\"))
        try:
            if not os.path.exists(pa):
                errs.append((relB, "src_missing")); stats["err"] += 1; continue
            if not os.path.exists(pb):
                errs.append((relB, "dst_missing")); stats["err"] += 1; continue
            if os.path.getsize(pa) != os.path.getsize(pb):
                errs.append((relB, "size_mismatch")); stats["err"] += 1; continue
            # 已是同一 inode -> 跳过
            if os.stat(pa).st_ino == os.stat(pb).st_ino:
                stats["skip_same_inode"] += 1
                log.write(json.dumps({"b": relB, "a": relA, "result": "already", "size": size}, ensure_ascii=False) + "\n")
                continue
            szb = os.path.getsize(pb)
            os.remove(pb)
            try:
                os.link(pa, pb)
            except Exception as e:
                shutil.copy2(pa, pb)  # 失败立即恢复原文件
                errs.append((relB, "link_fail_restored:" + str(e)))
                stats["err"] += 1
                continue
            nlink = os.stat(pb).st_nlink
            if nlink < 2:
                errs.append((relB, "nlink_bad"))
                stats["err"] += 1
                continue
            stats["ok"] += 1
            stats["freed"] += szb
            log.write(json.dumps({"b": relB, "a": relA, "result": "ok", "size": szb, "nlink": nlink}, ensure_ascii=False) + "\n")
        except Exception as e:
            errs.append((relB, "exc:" + str(e)))
            stats["err"] += 1

print(json.dumps({
    "plan_total": len(plan), "already_done": len(done), "this_run": len(todo),
    "stats": stats, "errs": errs[:20], "err_count": len(errs),
}, ensure_ascii=False, indent=1))
