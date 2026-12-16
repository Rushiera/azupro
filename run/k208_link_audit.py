# -*- coding: utf-8 -*-
"""k208_link_audit.py —— 双服硬链接巡检（todo #17）：一条命令出「正常 / 断链 / 写穿 / 变更」。

依据：
  - 台账 = baseline/azupro_link_log.jsonl（31,415 条，每行 {"b": 国服相对路径, "a": 日服相对路径,
    "result": "ok", "size": 字节, "nlink": 2}；2026-12-02 建立）
  - 判据（L3/azupro/A-资源坐标面.md §六）：
      正常 = 国服文件在 ∧ 日服文件在 ∧ nlink>=2 ∧ (st_ino, st_dev) 与日服一致 ∧ size == 台账
      断链 = 国服文件不在（missing_cn）/ 日服文件不在（missing_jp）/ nlink==1（被替换式更新断开）
      写穿 = nlink>=2 但 inode 与日服不同（正常不可能；出现即异常）
      变更 = 共享且 inode 一致但 size != 台账（日服被 Steam 更新过 / 或原地写入——需人工判）
用法：
  py-run workspace:azupro/raw/azupro/run/k208_link_audit.py            # 全量（约 6 万次 stat，几秒）
  py-run workspace:azupro/raw/azupro/run/k208_link_audit.py --head 500 # 只查前 500 条（快速抽查）
判据行（验收面）：一行汇总「正常 N / 断链 N / 写穿 N / 变更 N」；退出码 0 = 无写穿且无断链。
"""
import json
import os
import sys

JP = r"D:\SteamLibrary\Game\YostarGames\AZUPRO_JP\AzurPromiliaJP_Data\StreamingAssets"
CN = r"D:\SteamLibrary\Game\YostarGames\AzurPromilia\AzurPromilia_Game\AzurPromilia_Data\StreamingAssets"
RUN = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.normpath(os.path.join(RUN, "..", "baseline", "azupro_link_log.jsonl"))


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    head = None
    for i, a in enumerate(argv):
        if a == "--head" and i + 1 < len(argv):
            head = int(argv[i + 1])
    if not os.path.exists(LOG):
        print("MISSING|%s" % LOG)
        return 3
    n = ok = miss_cn = miss_jp = nlink1 = inode_diff = size_diff = 0
    samples = {"missing_cn": [], "nlink1": [], "inode_diff": [], "size_diff": []}
    with open(LOG, encoding="utf-8") as f:
        for line in f:
            if head is not None and n >= head:
                break
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            n += 1
            cn = os.path.join(CN, rec["b"].replace("/", os.sep))
            jp = os.path.join(JP, rec["a"].replace("/", os.sep))
            try:
                sc = os.stat(cn)
            except OSError:
                miss_cn += 1
                if len(samples["missing_cn"]) < 5:
                    samples["missing_cn"].append(rec["b"])
                continue
            try:
                sj = os.stat(jp)
            except OSError:
                miss_jp += 1
                continue
            if sc.st_nlink < 2:
                nlink1 += 1
                if len(samples["nlink1"]) < 5:
                    samples["nlink1"].append(rec["b"])
                continue
            if (sc.st_ino, sc.st_dev) != (sj.st_ino, sj.st_dev):
                inode_diff += 1
                if len(samples["inode_diff"]) < 5:
                    samples["inode_diff"].append(rec["b"])
                continue
            if sc.st_size != rec.get("size"):
                size_diff += 1
                if len(samples["size_diff"]) < 5:
                    samples["size_diff"].append("%s (%d -> %d)" % (rec["b"], rec.get("size", -1), sc.st_size))
                continue
            ok += 1
    broken = miss_cn + miss_jp + nlink1
    print("total=%d 正常=%d 断链=%d（missing_cn=%d missing_jp=%d nlink1=%d） 写穿=%d 变更=%d"
          % (n, ok, broken, miss_cn, miss_jp, nlink1, inode_diff, size_diff))
    for k, v in samples.items():
        if v:
            print("  样本[%s]: %s" % (k, v))
    return 0 if (inode_diff == 0 and broken == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
