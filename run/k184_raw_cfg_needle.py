# -*- coding: utf-8 -*-
"""k184_raw_cfg_needle.py —— 在小体积 raw 文件里按 needle 找配置（明文与 XOR0x40 双形态）。

为什么：InputDispatchRules.json 这类配置走 YooAsset **raw file** 通道（不是 bundle），
目录里只有内容寻址文件名，唯一可定位的判据是内容 needle；raw 文件整份 XOR 0x40
（FileStreamDecryption.ReadFileData），所以要同时试明文与 XOR 两种形态。

用法：
  py-run workspace:azupro/raw/azupro/run/k184_raw_cfg_needle.py <pkgDir> <maxSizeBytes> <needle1,needle2,...>
例：
  py-run workspace:azupro/raw/azupro/run/k184_raw_cfg_needle.py <raw_streaming_package> 1048576 actionMapName,InputDispatchRules

判据：命中输出 文件 / 大小 / 形态(plain|xor) / 偏移；0 命中输出 NONE（不是错误）。
边界：只读；不写盘。
"""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main(argv):
    if len(argv) < 3:
        print("usage: k184_raw_cfg_needle.py <pkgDir> <maxSize> <needle1,needle2>")
        return 2
    base = argv[0]
    maxsize = int(argv[1])
    plains = [s.encode("utf-8") for s in argv[2].split(",") if s]
    pats = []
    for p in plains:
        pats.append((p.decode("utf-8", "replace"), "plain", p))
        pats.append((p.decode("utf-8", "replace"), "xor", bytes(c ^ 0x40 for c in p)))

    files = [f for f in os.listdir(base) if f.endswith(".r")]
    sel = []
    for f in files:
        try:
            sz = os.path.getsize(os.path.join(base, f))
        except OSError:
            continue
        if 0 < sz <= maxsize:
            sel.append((f, sz))
    print("pkg=%s files=%d selected(<=%d)=%d totalSelected=%d B" % (
        os.path.basename(base), len(files), maxsize, len(sel), sum(s for _, s in sel)))

    def scan(item):
        f, sz = item
        out = []
        try:
            with open(os.path.join(base, f), "rb") as fh:
                data = fh.read()
        except OSError as exc:
            return f, sz, [("read_err", str(exc)[:60], -1)]
        for name, kind, nd in pats:
            i = data.find(nd)
            if i >= 0:
                out.append((name, kind, i))
        return f, sz, out

    t0 = time.time()
    hit_files = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for f, sz, out in ex.map(scan, sel):
            if out:
                hit_files.append((f, sz, out))
                print("HIT %s %d %s" % (f, sz, out[:6]), flush=True)
    print("scanned=%d hitFiles=%d %.1fs" % (len(sel), len(hit_files), time.time() - t0))
    if not hit_files:
        print("NONE（0 命中，不是错误）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
